"""Adjudication logic.

Keeps three independent statuses:
  - execution_status: whether the code ran successfully
  - contract_status: whether the experiment was compliant
  - scientific_verdict: whether the hypothesis is supported

A negative result is not an execution failure.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from expcon.lifecycle.state import RunState
from expcon.contract.canonical import compute_contract_hash
from expcon.adjudication.acceptance import evaluate_acceptance
from expcon.evidence.collection import locate_evidence
from expcon.evidence.selection import read_receipt, verified_receipt
from expcon.hashing.digest import file_sha256
from expcon.util.json_io import atomic_json, file_lock


class ScientificVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class ExecutionStatus(str, Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


class ContractStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    VIOLATION = "VIOLATION"
    UNKNOWN = "UNKNOWN"


class EvidenceStatus(str, Enum):
    VERIFIED = "VERIFIED"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


@dataclass
class AdjudicationResult:
    """The result of adjudicating a run."""

    run_id: str
    experiment_id: str
    version: str
    execution_status: str
    contract_status: str
    evidence_status: str
    scientific_verdict: str
    evidence_valid: bool
    contract_valid: bool
    details: dict[str, Any] = field(default_factory=dict)
    adjudicated_at: str = ""
    adjudicator: str = "expcon"
    independent_verification: str = "NOT_REQUESTED"
    reproducibility: str = "NOT_EVALUATED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "experiment_id": self.experiment_id,
            "version": self.version,
            "execution_status": self.execution_status,
            "contract_status": self.contract_status,
            "evidence_status": self.evidence_status,
            "scientific_verdict": self.scientific_verdict,
            "evidence_valid": self.evidence_valid,
            "contract_valid": self.contract_valid,
            "details": self.details,
            "adjudicated_at": self.adjudicated_at,
            "adjudicator": self.adjudicator,
            "independent_verification": self.independent_verification,
            "reproducibility": self.reproducibility,
        }


class Adjudicator:
    """Adjudicates a run by evaluating execution, contract, and evidence status."""

    def __init__(self, workspace_root: Path | str):
        self.workspace_root = Path(workspace_root).resolve()

    def adjudicate(self, run_id: str, *, evidence_dir: Path | None = None) -> AdjudicationResult:
        """Adjudicate a run based on its evidence and execution status."""
        from expcon.lifecycle.experiment_state import ExperimentLifecycle

        lifecycle = ExperimentLifecycle(self.workspace_root)
        with file_lock(lifecycle.run_dir(run_id) / ".evidence.lock"):
            return self._adjudicate(lifecycle, run_id, evidence_dir)

    def _adjudicate(self, lifecycle, run_id: str, evidence_dir: Path | None) -> AdjudicationResult:
        run = lifecycle.load_run(run_id)

        # Determine execution status from run state
        if run.state in (RunState.RESULTS_AVAILABLE, RunState.EVIDENCE_FETCHED,
                         RunState.EVIDENCE_VERIFIED, RunState.ADJUDICATED):
            exec_status = ExecutionStatus.COMPLETED
        elif run.state in (RunState.FAILED_EXECUTION, RunState.INVALID_RUN):
            exec_status = ExecutionStatus.FAILED
        elif run.state == RunState.BLOCKED:
            exec_status = ExecutionStatus.BLOCKED
        else:
            exec_status = ExecutionStatus.UNKNOWN
        # Evidence invalidation is independent of whether the process completed.
        results_file = lifecycle.run_dir(run_id) / "results.json"
        if exec_status == ExecutionStatus.UNKNOWN and results_file.is_file():
            try:
                success = json.loads(results_file.read_text()).get("success")
                if success is True:
                    exec_status = ExecutionStatus.COMPLETED
                elif success is False:
                    exec_status = ExecutionStatus.FAILED
            except (OSError, ValueError, AttributeError):
                pass  # Missing/invalid operational facts remain UNKNOWN.

        # Verify evidence - check both runs/ and fetched/ directories
        selected = locate_evidence(self.workspace_root, run)
        evidence_dir = evidence_dir or selected
        evidence_valid = False
        evidence_id = None
        evidence_status = EvidenceStatus.UNKNOWN

        if evidence_dir.exists():
            from expcon.evidence.evidence import EvidenceVerifier

            # Find bundle path
            bundle_path: Path | None = lifecycle.run_dir(run_id) / "bundle"
            if bundle_path is not None and not bundle_path.is_dir():
                bundle_path = None
            exp_dir = self._find_experiment_dir(run.experiment_id, run.version)
            if exp_dir and bundle_path is None:
                bundle_dir = exp_dir / "bundle"
                if bundle_dir.exists():
                    bundle_path = bundle_dir

            verification = EvidenceVerifier(evidence_dir, bundle_path, expected_run=run).verify()
            evidence_valid = verification["verified"]
            evidence_id = verification.get("evidence_id")
            if run.metadata.get("evidence_path") and evidence_dir.resolve() != selected.resolve():
                evidence_valid = False
            evidence_status = EvidenceStatus.VERIFIED if evidence_valid else EvidenceStatus.INVALID
        else:
            evidence_status = EvidenceStatus.UNKNOWN

        # Check contract compliance
        contract = self._trusted_contract(run)
        contract_valid = contract is not None
        contract_status = ContractStatus.COMPLIANT if contract_valid else ContractStatus.VIOLATION

        # Determine scientific verdict
        eligible = (
            evidence_valid and contract_valid and exec_status == ExecutionStatus.COMPLETED
            and run.state in {RunState.EVIDENCE_VERIFIED, RunState.ADJUDICATED}
        )
        independent: dict[str, Any] = {"status": "NOT_REQUESTED"}
        scientific_verdict = ScientificVerdict.INCONCLUSIVE
        if contract and contract.get("schema_version") == 2:
            independent = {"status": "BLOCKED", "reasons": ["VERIFIED_EVIDENCE_REQUIRED"]}
            eligible = eligible and verified_receipt(self.workspace_root, run, evidence_id)
            if eligible and evidence_id:
                independent = self._review(lifecycle, run, contract, evidence_dir, evidence_id)
                if independent["status"] == "AGREED":
                    scientific_verdict = self._evaluate_metrics(independent["observations"], run)
        elif eligible:
            scientific_verdict = self._determine_scientific_verdict(run, evidence_dir, True)

        runtime: dict[str, Any] = {}
        if run.backend == "local":
            from expcon.runner.runtime import runtime_status
            runtime = runtime_status(lifecycle.run_dir(run_id))
            if evidence_valid and (evidence_dir / "results.json").is_file():
                runtime = json.loads((evidence_dir / "results.json").read_bytes()).get("runtime", {})
        result = AdjudicationResult(
            run_id=run_id,
            experiment_id=run.experiment_id,
            version=run.version,
            execution_status=exec_status.value,
            contract_status=contract_status.value,
            evidence_status=evidence_status.value,
            scientific_verdict=scientific_verdict.value,
            evidence_valid=evidence_valid,
            contract_valid=contract_valid,
            independent_verification=independent["status"],
            details={
                "run_state": run.state.value,
                "runtime": runtime,
                "backend": run.backend,
                "kernel": run.kernel,
                "accelerator": run.accelerator,
                "contract_hash": run.contract_hash,
                "bundle_id": run.bundle_id,
                "candidate_evidence": str(evidence_dir),
                "evidence_id": evidence_id,
                "review": independent,
                "eligible": eligible,
            },
            adjudicated_at=datetime.now(timezone.utc).isoformat(),
        )

        # Persist adjudication
        adj_file = (self.workspace_root / ".expcon" / "runs" / run_id /
                    "adjudications" / f"{uuid.uuid4().hex}.json")
        atomic_json(adj_file, result.to_dict(), replace=False)

        run = lifecycle.load_run(run_id)
        run.metadata["adjudication_path"] = str(adj_file.relative_to(self.workspace_root))
        run.metadata["adjudication_sha256"] = file_sha256(adj_file)
        lifecycle._save_run(run)

        # Update run state
        if eligible and run.state == RunState.EVIDENCE_VERIFIED:
            lifecycle.update_run_state(run_id, RunState.ADJUDICATED, reason="Adjudication complete")

        return result

    def independent_review(self, run_id: str) -> dict[str, Any]:
        """Review without adjudicating. A quarantined run cannot reroll its decision."""
        from expcon.evidence.selection import check_selected
        from expcon.lifecycle.experiment_state import ExperimentLifecycle

        lifecycle = ExperimentLifecycle(self.workspace_root)
        with file_lock(lifecycle.run_dir(run_id) / ".evidence.lock"):
            run = lifecycle.load_run(run_id)
            contract = self._trusted_contract(run)
            if not contract or run.state not in {RunState.EVIDENCE_VERIFIED, RunState.ADJUDICATED}:
                raise ValueError("VERIFIED_EVIDENCE_REQUIRED")
            if contract.get("schema_version") != 2:
                return {"status": "NOT_REQUESTED"}
            check = check_selected(self.workspace_root, run)
            if not check["verified"]:
                raise ValueError("INVALID_EVIDENCE")
            if not verified_receipt(self.workspace_root, run, check["evidence_id"]):
                raise ValueError("VERIFIED_EVIDENCE_REQUIRED")
            return self._review(lifecycle, run, contract, locate_evidence(self.workspace_root, run), check["evidence_id"])

    def _review(self, lifecycle, run, contract, directory, evidence_id) -> dict[str, Any]:
        from expcon.verification.engine import review
        if run.metadata.get("quarantine"):
            return run.metadata["quarantine"]
        if run.metadata.get("review_path"):
            try:
                stored = read_receipt(self.workspace_root, run, "review")
                if (
                    run.metadata.get("review_sha256")
                    and stored.get("evidence_id") == evidence_id
                    and stored.get("run_id") == run.run_id
                    and stored.get("contract_hash") == run.contract_hash
                    and stored.get("bundle_id") == run.bundle_id
                ):
                    return stored
            except (KeyError, OSError, ValueError, TypeError):
                pass
            return {"status": "QUARANTINED", "reasons": ["REVIEW_CHANGED"]}
        report = review(self.workspace_root, directory, contract, evidence_id)
        report.update(run_id=run.run_id, contract_hash=run.contract_hash, bundle_id=run.bundle_id)
        report_path = lifecycle.run_dir(run.run_id) / "reviews" / f"{uuid.uuid4().hex}.json"
        atomic_json(report_path, report, replace=False)
        run.metadata["review_path"] = str(report_path.relative_to(self.workspace_root))
        run.metadata["review_sha256"] = file_sha256(report_path)
        if report["status"] == "QUARANTINED":
            run.metadata["quarantine"] = report
        lifecycle._save_run(run, event="INDEPENDENT_REVIEW", reason=report["status"])
        return report

    def _check_contract_compliance(self, run) -> bool:
        """Check whether the run used the correct contract."""
        return self._trusted_contract(run) is not None

    def _trusted_contract(self, run) -> dict[str, Any] | None:
        """Retained lock and immutable snapshot must agree with expected run identity."""
        retained = run.metadata.get("frozen_contract")
        retained_lock = run.metadata.get("frozen_lock", {})
        if retained is not None:
            identity = retained.get("experiment", {})
            if (compute_contract_hash(retained) == run.contract_hash
                    and retained_lock.get("contract_hash") == run.contract_hash
                    and identity.get("id") == run.experiment_id and identity.get("version") == run.version):
                return retained
            return None
        experiment_dir = self._find_experiment_dir(run.experiment_id, run.version)
        if experiment_dir is None or not run.contract_hash:
            return None
        try:
            lock = json.loads((experiment_dir / "contract.lock.json").read_text())
            contract = json.loads((experiment_dir / "bundle" / "resolved_contract.json").read_text())
            if lock.get("contract_hash") != run.contract_hash or compute_contract_hash(contract) != run.contract_hash:
                return None
            identity = contract.get("experiment", {})
            if identity.get("id") != run.experiment_id or identity.get("version") != run.version:
                return None
            return contract
        except (OSError, ValueError, TypeError):
            return None

    def _determine_scientific_verdict(
        self,
        run,
        evidence_dir: Path,
        evidence_valid: bool,
    ) -> ScientificVerdict:
        """Determine the scientific verdict from evidence metrics."""
        if not evidence_valid:
            return ScientificVerdict.INCONCLUSIVE

        # Only the frozen declared observation source is scientific authority.
        # Directory scanning must not choose a convenient aggregate/verdict file.
        from expcon.util.path import contained_path
        contract = self._trusted_contract(run)
        if contract is None:
            return ScientificVerdict.INCONCLUSIVE
        try:
            relative = contract.get("evaluation", {}).get("metrics_file", "metrics.json")
            path = contained_path(evidence_dir / "outputs", relative)
            if not path.is_file():
                return ScientificVerdict.INCONCLUSIVE
            from expcon.verification.policy import strict_json
            observations = strict_json(path.read_bytes())
            if not isinstance(observations, dict):
                return ScientificVerdict.INCONCLUSIVE
            return self._evaluate_metrics(observations, run)
        except (OSError, ValueError, TypeError):
            return ScientificVerdict.INCONCLUSIVE

    def _evaluate_metrics(self, metrics: dict[str, Any], run) -> ScientificVerdict:
        contract = self._trusted_contract(run)
        if contract is None:
            return ScientificVerdict.INCONCLUSIVE
        rule = contract.get("evaluation", {}).get("acceptance")
        return ScientificVerdict(evaluate_acceptance(rule, metrics))

    def _evaluate_aggregate(self, results: dict[str, Any], run) -> ScientificVerdict:
        # Aggregate verdict strings are observations, never independent authority.
        return self._evaluate_metrics(results, run)

    def _find_experiment_dir(self, experiment_id: str, version: str) -> Optional[Path]:
        """Find the experiment directory for a given ID and version."""
        # Search common locations
        search_dirs = [
            self.workspace_root / "experiments",
            self.workspace_root / "examples",
            self.workspace_root.parent / "experiments" if self.workspace_root.name != "experiments" else None,
        ]

        for search_dir in search_dirs:
            if search_dir and search_dir.exists():
                for exp_dir in search_dir.iterdir():
                    if exp_dir.is_dir():
                        contract_path = exp_dir / "EXPERIMENT.yaml"
                        if contract_path.exists():
                            try:
                                from expcon.contract.contract import load_contract

                                contract = load_contract(contract_path)
                                if contract.experiment_id == experiment_id and contract.version == version:
                                    return exp_dir
                            except Exception:
                                pass
        return None


def adjudicate(workspace_root: Path | str, run_id: str) -> AdjudicationResult:
    """Convenience function to adjudicate a run."""
    adjudicator = Adjudicator(workspace_root)
    return adjudicator.adjudicate(run_id)
