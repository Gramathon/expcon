"""Scripted public demonstration and reusable, credential-free synthetic fixture."""

from __future__ import annotations

import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any

from expcon.bundle.bundle import BundleVerifier
from expcon.contract.operations import diff_experiment
from expcon.evidence.collection import locate_evidence
from expcon.hashing.digest import file_sha256
from expcon.service import operations
from expcon.service.controller import ExperimentService
from expcon.verification.policy import provision

GRAPH = {
    "nodes": 6,
    "edges": [
        [0, 1, 2],
        [0, 2, 1],
        [1, 3, 7],
        [2, 3, 2],
        [3, 4, 2],
        [4, 5, 2],
        [0, 5, 15],
    ],
}


def prepare_workspace(root: Path, project: str) -> None:
    """Create a fresh example workspace. Never install into an existing workspace."""
    root.mkdir(parents=True, exist_ok=False)
    (root / "pyproject.toml").write_text(f'[project]\nname="{project}"\nversion="1"\n')
    if not (Path(sys.prefix) / "bin/python").is_file():
        raise ValueError("Run the demo in an installed virtual environment")
    (root / ".venv").symlink_to(sys.prefix, target_is_directory=True)
    (root / "workload.lock").write_text(
        f'version=1\nrequires-python=">=3.10"\n[[package]]\nname="{project}"\n'
        'version="1"\nsource={virtual="."}\ndependencies=[]\n'
    )


def prepare(root: Path, graph: dict) -> dict:
    prepare_workspace(root, "route-study")
    resources = files("expcon").joinpath("resources/examples/routes")
    for name in ("producer", "enumerate_paths", "relax"):
        (root / f"{name}.py").write_bytes(resources.joinpath(f"{name}.py").read_bytes())
    checkers = [
        provision(root, root / f"{name}.py", verifier_id=name, version="v1")
        for name in ("enumerate_paths", "relax")
    ]
    fixture = root / "graph.json"
    fixture.write_text(json.dumps({"sample": graph}, sort_keys=True))
    return {
        "protocol": "expcon-review-v1",
        "policy": "unanimous",
        "study": "exploratory",
        "evidence_kind": "exact_witness",
        "artifacts": ["route.json"],
        "fixtures": [
            {"id": "graph", "partition": "development", **provision(root, fixture)}
        ],
        "verifiers": checkers,
        "proxies": ["estimated_saving"],
        "gates": ["optimal"],
    }


def route_contract(
    root: Path,
    graph: dict,
    route: list[int],
    policy: dict,
    name: str,
    seed: int = 7,
    require_optimal: bool = True,
) -> dict:
    rule: dict = {"metric": "saving", "operator": ">", "threshold": 0}
    statement = "This route beats the direct edge"
    if require_optimal:
        statement += " and is optimal"
        rule = {"all": [rule, {"metric": "optimal", "operator": "==", "threshold": 1}]}
    else:
        policy = {**policy, "gates": []}
    return {
        "schema_version": 2,
        "bundle_identity_algorithm": "expcon-bundle-v3",
        "experiment": {"id": name, "version": "v001", "title": "Route selection"},
        "hypothesis": {"statement": statement},
        "source": {"repository": "."},
        "execution": {
            "allowed_backends": ["local"],
            "stages": [{"id": "estimate", "entrypoint": "producer.py"}],
        },
        "environment": {
            "dependency_lock": {
                "path": "workload.lock",
                "sha256": file_sha256(root / "workload.lock"),
            }
        },
        "data": {"environment": "tiny-dag-v1", "kind": "synthetic"},
        "evaluation": {
            "primary_metric": "saving",
            "acceptance": rule,
            "review": policy,
        },
        "outputs": {"required": ["metrics.json", "route.json"]},
        "reproducibility": {"level": "seeded", "seed": seed},
        "scientific_parameters": {"graph": graph, "route": route},
    }


def freeze(service: ExperimentService, contract: dict) -> str:
    ref = "experiments/" + contract["experiment"]["id"]
    service.init(ref, contract)
    draft = service.inspect(ref)
    if draft["frozen"] or draft["state"] != "DRAFT":
        raise ValueError("EXPECTED_FRESH_DRAFT")
    service.validate(ref)
    candidate = service.preflight(ref)
    service.validate(ref)
    service.freeze(ref, candidate["candidate_id"])
    service.validate(ref)
    if diff_experiment(service.experiment(ref))["divergence_detected"]:
        raise ValueError("FROZEN_EXPERIMENT_DIVERGED")
    bundled = service.bundle(ref)
    service.validate(ref)
    if (
        BundleVerifier(
            service.path(bundled["bundle_path"]), candidate["candidate_id"]
        ).verify()["status"]
        != "PASS"
    ):
        raise ValueError("BUNDLE_CHECK_FAILED")
    return ref


def execute(service: ExperimentService, ref: str) -> str:
    service.inspect(ref)
    service.validate(ref)
    result = operations.run(
        service.root, service.experiment(ref), "local", None, "none", (), (), True
    )
    if result.get("status") != "COMPLETED":
        raise ValueError(f"EXECUTION_FAILED: {result}")
    return result["run_id"]


def finish(service: ExperimentService, ref: str, run_id: str) -> dict[str, Any]:
    service.validate(ref)
    if service.status(run_id).get("state") != "RESULTS_AVAILABLE":
        raise ValueError("RESULTS_UNAVAILABLE")
    service.validate(ref)
    service.fetch(run_id)
    service.validate(ref)
    if not service.verify(run_id)["verified"]:
        raise ValueError("EVIDENCE_INVALID")
    service.validate(ref)
    decision = service.adjudicate(run_id)
    run = service.lifecycle.load_run(run_id)
    metrics = json.loads(
        (locate_evidence(service.root, run) / "outputs/metrics.json").read_text()
    )
    return {
        "run_id": run_id,
        "contract_hash": run.contract_hash,
        "bundle_id": run.bundle_id,
        "estimated_saving": metrics["estimated_saving"],
        **{
            k: decision[k]
            for k in (
                "execution_status",
                "contract_status",
                "evidence_status",
                "independent_verification",
                "scientific_verdict",
                "reproducibility",
            )
        },
        "review": decision["details"]["review"],
    }


def demonstrate(root: Path) -> dict[str, Any]:
    root = root.resolve()
    policy = prepare(root, GRAPH)
    service = ExperimentService(root)
    runs: list[dict] = []
    for name, path in [("shortcut", [0, 1, 5]), ("detour", [0, 2, 3, 4, 5])]:
        contract = route_contract(root, GRAPH, path, policy, name)
        proposal = {"hypothesis": contract["hypothesis"]["statement"], "route": path}
        if runs:
            if runs[0]["independent_verification"] != "QUARANTINED":
                raise ValueError("EXPECTED_REJECTION")
            proposal.update(
                successor_of=runs[0]["run_id"], deviation="Use only existing edges"
            )
        service.record("proposals", proposal)
        ref = freeze(service, contract)
        run_id = execute(service, ref)
        result = finish(service, ref, run_id)
        service.record(
            "decisions",
            {
                "interpretation": result["scientific_verdict"],
                "referenced_runs": [run_id],
            },
        )
        runs.append({"experiment": ref, **result})
    if runs[1]["scientific_verdict"] != "SUPPORTED":
        raise ValueError("EXPECTED_VALID_WITNESS")
    return {"workspace": str(root), "mode": "scripted", "runs": runs}
