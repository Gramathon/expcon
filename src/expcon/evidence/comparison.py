"""Report observed execution facts and compare specific sealed artifacts."""

from __future__ import annotations

import json
from pathlib import Path

from expcon.contract.canonical import compute_scientific_design_hash_v2
from expcon.evidence.collection import locate_evidence
from expcon.evidence.selection import check_selected
from expcon.hashing.digest import file_sha256
from expcon.lifecycle.experiment_state import ExperimentLifecycle, RunRecord
from expcon.runner.runtime import runtime_status
from expcon.util.path import contained_path


def _evidence(root: Path, run: RunRecord) -> Path:
    if (
        run.state.value not in {"EVIDENCE_VERIFIED", "ADJUDICATED"}
        or not check_selected(root, run)["verified"]
    ):
        raise ValueError("VERIFIED_EVIDENCE_REQUIRED")
    return locate_evidence(root, run)


def resources(root: Path, run_id: str) -> dict:
    lifecycle = ExperimentLifecycle(root)
    run = lifecycle.load_run(run_id)
    facts = {
        "run_id": run_id,
        "state": run.state.value,
        "backend": run.backend,
        "accelerator_label": run.accelerator,
        "physical_execution": "UNATTESTED",
        "performance_improvement": "NOT_EVALUATED",
        "operational_readiness": "NOT_EVALUATED",
        "accelerator_seconds": None,
        "transfer_seconds": None,
    }
    if run.state.value not in {"EVIDENCE_VERIFIED", "ADJUDICATED"}:
        return {
            **facts,
            "observations": "UNAVAILABLE",
            "runtime": runtime_status(lifecycle.run_dir(run_id))
            if run.backend == "local"
            else None,
        }
    evidence = _evidence(root, run)
    results = evidence / "results.json"
    receipt = (
        json.loads(results.read_bytes()).get("runtime")
        if run.backend == "local" and results.is_file()
        else None
    )
    environment = json.loads((evidence / "environment.json").read_text())
    measurements = []
    for stage in run.metadata["frozen_contract"]["execution"]["stages"]:
        path = contained_path(evidence, f"stages/{stage['id']}/process.json")
        if path.is_file():
            data = json.loads(path.read_text())
            measurements.append(
                {
                    "stage": stage["id"],
                    "elapsed_seconds": data.get("duration_seconds"),
                    "controller_children_cpu_seconds": data.get(
                        "controller_children_cpu_seconds"
                    ),
                }
            )
    return {
        **facts,
        "observations": "SEALED",
        "runtime": receipt,
        "runtime_environment_identity": environment.get("runtime_environment_identity"),
        "platform": environment.get("platform"),
        "python_version": environment.get("python_version"),
        "reported_accelerator": environment.get("accelerator"),
        "stages": measurements,
        "evidence_bytes": sum(
            p.stat().st_size for p in evidence.rglob("*") if p.is_file()
        ),
    }


def compare(root: Path, reference: str, candidate: str, output: str) -> dict:
    lifecycle = ExperimentLifecycle(root)
    records: list[dict] = []
    for run_id in (reference, candidate):
        run = lifecycle.load_run(run_id)
        evidence = _evidence(root, run)
        contract = run.metadata["frozen_contract"]
        if output not in contract["outputs"]["required"]:
            raise ValueError("REQUIRED_OUTPUT_ONLY")
        records.append(
            {
                "run_id": run_id,
                "bundle_id": run.bundle_id,
                "design_hash": compute_scientific_design_hash_v2(contract),
                "sha256": file_sha256(contained_path(evidence / "outputs", output)),
                "runtime": resources(root, run_id),
            }
        )
    a, b = records
    identities = [row["runtime"]["runtime_environment_identity"] for row in records]
    return {
        "reference": a,
        "candidate": b,
        "output": output,
        "same_design": a["design_hash"] == b["design_hash"],
        "same_bundle": a["bundle_id"] == b["bundle_id"],
        "same_environment": identities[0] == identities[1] if all(identities) else None,
        "byte_equivalent": a["sha256"] == b["sha256"],
        "distinct_run_ids": reference != candidate,
        "scope": "REQUIRED_OUTPUT_BYTES",
    }
