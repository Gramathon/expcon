"""Small, local admission DAG. Only selected controller evidence can advance it."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import jsonschema

from expcon.bundle.bundle import BundleVerifier
from expcon.contract.canonical import compute_scientific_design_hash_v2
from expcon.contract.contract import _load_schema
from expcon.contract.operations import diff_experiment
from expcon.evidence.selection import selected_result
from expcon.hashing.digest import sha256_hex
from expcon.lifecycle.experiment_state import RunRecord
from expcon.service import operations
from expcon.service.controller import ExperimentService
from expcon.util.json_io import atomic_json, file_lock
from expcon.util.path import safe_identifier
from expcon.verification.policy import material

TERMINAL = {
    "SUPPORTED",
    "NOT_SUPPORTED",
    "QUARANTINED",
    "INCONCLUSIVE",
    "FAILED",
    "SKIPPED",
}
VALID_DECISIONS = {"SUPPORTED", "NOT_SUPPORTED"}


def _links(arm: dict) -> set[str]:
    return set(arm.get("requires", {})) | {
        arm[key] for key in ("control", "replicate_of") if key in arm
    }


def _ordered(plan: dict) -> list[dict]:
    try:
        jsonschema.validate(plan, _load_schema("campaign-v1.json"))
    except jsonschema.ValidationError as exc:
        raise ValueError(f"INVALID_CAMPAIGN: {exc.json_path}") from exc
    pending = list(plan["arms"])
    ids = {safe_identifier(a["id"]) for a in pending}
    if len(ids) != len(pending) or not set(plan["objective"]) <= ids:
        raise ValueError("DUPLICATE_ARM_OR_UNKNOWN_OBJECTIVE")
    done: dict[str, dict] = {}
    while pending:
        ready = next((arm for arm in pending if _links(arm) <= done.keys()), None)
        if not ready:
            raise ValueError("UNKNOWN_OR_CYCLIC_ARM_DEPENDENCY")
        done[ready["id"]] = ready
        pending.remove(ready)
    return list(done.values())


def _outcome(root: Path, run: RunRecord) -> dict:
    record: dict[str, Any] = {"run_id": run.run_id, "state": run.state.value}
    if run.state.value in {"EVIDENCE_INVALID", "INVALID_RUN"}:
        return {**record, "outcome": "INVALID"}
    if run.state.value in {"BLOCKED", "FAILED_EXECUTION"}:
        from expcon.runner.runtime import runtime_status

        receipt = (
            runtime_status(root / ".expcon/runs" / run.run_id)
            if run.backend == "local"
            else {}
        )
        return {
            **record,
            "outcome": "FAILED",
            "reason": receipt.get("outcome", run.state.value),
        }
    if run.state.value != "ADJUDICATED":
        return {**record, "outcome": "PENDING"}
    selection = selected_result(root, run)
    if not selection["adjudication_current"]:
        return {
            **record,
            "outcome": "INVALID",
            "reasons": selection["selection_issues"],
        }
    result = selection["adjudication"]
    independent = result["independent_verification"]
    if (
        result["execution_status"],
        result["contract_status"],
        result["evidence_status"],
    ) != ("COMPLETED", "COMPLIANT", "VERIFIED"):
        return {**record, "outcome": "INVALID"}
    outcome = result["scientific_verdict"]
    if independent == "QUARANTINED":
        outcome = "QUARANTINED"
    elif (
        run.metadata.get("frozen_contract", {}).get("schema_version") == 2
        and independent != "AGREED"
    ):
        outcome = "INVALID"
    return {
        **record,
        "outcome": outcome,
        "evidence_id": result["details"]["evidence_id"],
        "independent_verification": independent,
        "scientific_verdict": result["scientific_verdict"],
        "reasons": result["details"]["review"].get("reasons", []),
        "criteria": result["details"]["review"].get("criteria", []),
    }


class Campaign:
    def __init__(self, root: Path | str):
        self.service = ExperimentService(root)
        self.root = self.service.root

    def directory(self, campaign_id: str) -> Path:
        return self.service.path(f".expcon/campaigns/{safe_identifier(campaign_id)}")

    def _identity(self, arm: dict) -> dict:
        ref = arm["experiment"]
        inspected = self.service.inspect(ref)
        validated = self.service.validate(ref)
        contract = inspected["contract"]
        if not inspected["frozen"] or contract["schema_version"] != 2:
            raise ValueError("FROZEN_REVIEWED_CONTRACT_REQUIRED")
        if "local" not in contract["execution"]["allowed_backends"]:
            raise ValueError("CAMPAIGN_REQUIRES_LOCAL_BACKEND")
        material(self.root, contract)
        path = self.service.experiment(ref)
        if diff_experiment(path)["divergence_detected"]:
            raise ValueError("FROZEN_EXPERIMENT_DIVERGED")
        bundle_id = inspected["identity"]["identity"]["bundle_id"]
        if (
            BundleVerifier(path / "bundle", expected_bundle_id=bundle_id).verify()[
                "status"
            ]
            != "PASS"
        ):
            raise ValueError("VERIFIED_BUNDLE_REQUIRED")
        for value in arm.get("inputs", {}).values():
            self.service.path(value)
        return {
            "contract_hash": validated["contract_hash"],
            "bundle_id": bundle_id,
            "design_hash": compute_scientific_design_hash_v2(contract),
            "hypothesis": contract["hypothesis"]["statement"],
            "acceptance": contract["evaluation"]["acceptance"],
            "study": contract["evaluation"]["review"]["study"],
        }

    def prepare(self, plan: dict) -> dict:
        identities: dict[str, dict] = {}
        seen: dict[str, str] = {}
        for arm in _ordered(plan):
            identity = self._identity(arm)
            design = identity["design_hash"]
            original = seen.get(design)
            replica = arm.get("replicate_of")
            if original is not None and not replica:
                raise ValueError(f"DUPLICATE_DESIGN: {arm['id']} repeats {original}")
            if replica and identities[replica]["design_hash"] != design:
                raise ValueError("REPLICATION_DESIGN_MISMATCH")
            seen.setdefault(design, arm["id"])
            identities[arm["id"]] = identity
        frozen = {"plan": plan, "identities": identities}
        return {"plan_id": sha256_hex(frozen), **frozen}

    def register(self, plan: dict, expected_plan_id: str) -> dict:
        frozen = self.prepare(plan)
        if expected_plan_id != frozen["plan_id"]:
            raise ValueError("CAMPAIGN_CANDIDATE_CHANGED")
        path = self.directory(plan["id"]) / "registration.json"
        try:
            atomic_json(path, frozen, replace=False)
        except FileExistsError:
            if self._read(plan["id"]) != frozen:
                raise ValueError("CAMPAIGN_ALREADY_REGISTERED") from None
        return {
            "status": "REGISTERED",
            "campaign_id": plan["id"],
            "plan_id": expected_plan_id,
        }

    def _read(self, campaign_id: str) -> dict:
        path = self.directory(campaign_id) / "registration.json"
        registration = json.loads(path.read_text())
        payload = {key: registration[key] for key in ("plan", "identities")}
        if (
            registration["plan_id"] != sha256_hex(payload)
            or payload["plan"]["id"] != campaign_id
        ):
            raise ValueError("CAMPAIGN_REGISTRATION_CHANGED")
        return registration

    def _attempt(self, directory: Path, arm_id: str) -> Path:
        return directory / "attempts" / f"{safe_identifier(arm_id)}.json"

    def _observed(self, registration: dict, arm_id: str, attempt: Path) -> dict:
        reservation = json.loads(attempt.read_text())
        expected = registration["identities"][arm_id]
        if (
            reservation["plan_id"] != registration["plan_id"]
            or reservation["arm"] != arm_id
        ):
            return {"outcome": "INVALID", "reason": "ATTEMPT_CHANGED"}
        run_id = reservation["run_id"]
        try:
            run = self.service.lifecycle.load_run(run_id)
        except KeyError:
            return {
                "outcome": "UNKNOWN",
                "run_id": run_id,
                "reason": "SUBMISSION_OUTCOME_UNKNOWN",
            }
        if (
            run.contract_hash != expected["contract_hash"]
            or run.bundle_id != expected["bundle_id"]
            or run.metadata.get("campaign") != reservation
        ):
            return {
                "outcome": "INVALID",
                "run_id": run_id,
                "reason": "RUN_BINDING_MISMATCH",
            }
        return _outcome(self.root, run)

    def inspect(self, campaign_id: str) -> dict[str, Any]:
        """Read live, reverified controller state. Never consume a cached decision."""
        directory = self.directory(campaign_id)
        registration = self._read(campaign_id)
        plan = registration["plan"]
        rows: dict[str, dict] = {}
        attempts = 0
        for arm in _ordered(plan):
            name = arm["id"]
            attempt = self._attempt(directory, name)
            if attempt.exists():
                attempts += 1
                observation = self._observed(registration, name, attempt)
            elif any(rows[dep]["outcome"] not in TERMINAL for dep in _links(arm)):
                observation = {"outcome": "WAITING"}
            elif any(
                rows[dep]["outcome"] != wanted
                for dep, wanted in arm.get("requires", {}).items()
            ) or any(
                rows[arm[key]]["outcome"] not in VALID_DECISIONS
                for key in ("control", "replicate_of")
                if key in arm
            ):
                observation = {"outcome": "SKIPPED", "reason": "CONDITION_NOT_MET"}
            else:
                observation = {"outcome": "READY"}
            rows[name] = {**arm, **registration["identities"][name], **observation}

        outcomes = {name: row["outcome"] for name, row in rows.items()}
        ready = [name for name, state in outcomes.items() if state == "READY"]
        remaining = plan["max_runs"] - attempts
        achieved = all(outcomes[name] == "SUPPORTED" for name in plan["objective"])
        if set(outcomes.values()) & {"INVALID", "UNKNOWN"}:
            decision = "BLOCKED"
        elif "PENDING" in outcomes.values() and (
            achieved or not ready or not remaining
        ):
            decision = "AWAIT_RESULTS"
        elif achieved:
            decision = "PROMOTE"
        elif remaining <= 0:
            decision = "STOP_BUDGET"
        elif ready:
            decision = "CONTINUE"
        else:
            decision = "STOP_EXHAUSTED"
        return {
            "schema_version": 1,
            "campaign_id": campaign_id,
            "plan_id": registration["plan_id"],
            "opening_reference": plan["opening_reference"],
            "objective": plan["objective"],
            "decision": decision,
            "closing_runs": [rows[name]["run_id"] for name in plan["objective"]]
            if decision == "PROMOTE"
            else [],
            "attempts": attempts,
            "remaining": remaining,
            "eligible": ready if decision == "CONTINUE" else [],
            "arms": rows,
        }

    def checkpoint(self, campaign_id: str) -> dict:
        brief = self.inspect(campaign_id)
        digest = sha256_hex(brief)
        path = self.directory(campaign_id) / "checkpoints" / f"{digest}.json"
        try:
            atomic_json(path, brief, replace=False)
        except FileExistsError:
            if json.loads(path.read_text()) != brief:
                raise ValueError("CHECKPOINT_CHANGED") from None
        return {"checkpoint_id": digest, **brief}

    def run(self, campaign_id: str, arm_id: str) -> dict:
        """Reserve once under a lock, then release it so independent arms can run."""
        directory = self.directory(campaign_id)
        with file_lock(directory / "admission.lock"):
            brief = self.inspect(campaign_id)
            if arm_id not in brief["arms"]:
                raise ValueError("UNKNOWN_ARM")
            arm = brief["arms"][arm_id]
            if "run_id" in arm:
                return {
                    "status": "EXISTING",
                    "run_id": arm["run_id"],
                    "outcome": arm["outcome"],
                }
            if arm_id not in brief["eligible"]:
                raise ValueError(
                    f"ARM_NOT_ELIGIBLE: {brief['decision']}/{arm['outcome']}"
                )
            if self._identity(arm) != self._read(campaign_id)["identities"][arm_id]:
                raise ValueError("CAMPAIGN_ARM_CHANGED")
            reservation = {
                "plan_id": brief["plan_id"],
                "arm": arm_id,
                "run_id": "run-" + uuid.uuid4().hex,
                "id": campaign_id,
                "family": arm["family"],
            }
            atomic_json(self._attempt(directory, arm_id), reservation, replace=False)
        bindings = tuple(
            f"{key}={self.service.path(value)}"
            for key, value in arm.get("inputs", {}).items()
        )
        return operations.run(
            self.root,
            self.service.experiment(arm["experiment"]),
            "local",
            None,
            "none",
            bindings,
            (),
            True,
            reserved_run_id=reservation["run_id"],
            campaign=reservation,
            expected_bundle_id=arm["bundle_id"],
        )
