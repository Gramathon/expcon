"""Run the pre-registered controller comparison in a new, fully local workspace."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import shutil
import subprocess
import sys
from pathlib import Path

import expcon
from expcon.demo import execute, freeze
from expcon.evidence.collection import locate_evidence
from expcon.hashing.digest import file_sha256
from expcon.service.controller import ExperimentService
from expcon.util.json_io import atomic_json
from expcon.verification.policy import provision

from audit import audit, observations
from records import crosscheck
from report import summarize
from world import world

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PROTOCOL = REPO / "docs/validation/protocol-v1.json"


def setup(root):
    root.mkdir(parents=True, exist_ok=False)
    (root / ".venv").symlink_to(sys.prefix, target_is_directory=True)
    (root / "pyproject.toml").write_text(
        '[project]\nname="release-validation"\nversion="1"\n'
    )
    (root / "workload.lock").write_text(
        'version=1\nrequires-python=">=3.10"\n[[package]]\nname="release-validation"\n'
        'version="1"\nsource={virtual="."}\ndependencies=[]\n'
    )
    source = root / "src"
    source.mkdir()
    package = Path(expcon.__file__).resolve().parent
    for path in sorted(package.rglob("*")):
        if (
            path.is_file()
            and path.suffix in {".py", ".json"}
            and "__pycache__" not in path.parts
        ):
            destination = source / "expcon" / path.relative_to(package)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
    for name in ("driver.py", "world.py"):
        shutil.copyfile(HERE / name, source / name)
    shutil.copyfile(PROTOCOL, root / "protocol.json")
    return provision(
        root, HERE / "audit.py", verifier_id="independent_audit", version="v1"
    )


def registration(root, seed, protocol, checker, mode):
    fixture = {
        "graph": world(seed),
        "seed": seed,
        "budget_seconds": protocol["max_wall_seconds_per_arm"],
    }
    path = root / f"fixture-{seed}.json"
    atomic_json(path, {str(seed): fixture}, replace=False)
    pin = provision(root, path)
    gates = protocol["gates"]
    inventory = {
        d.metadata["Name"].lower().replace("_", "-"): d.version
        for d in importlib.metadata.distributions()
    }
    contract = {
        "schema_version": 2,
        "bundle_identity_algorithm": "expcon-bundle-v3",
        "experiment": {
            "id": f"E12_{seed}",
            "version": "v001",
            "title": "Matched controller benchmark",
        },
        "hypothesis": {
            "statement": "C and D avoid false promotions and D recovers without duplicate evaluation."
        },
        "source": {"repository": "."},
        "execution": {
            "allowed_backends": ["local"],
            "source": {"entrypoint": "src/driver.py", "include": ["src"]},
            "stages": [{"id": "measure", "entrypoint": "src/driver.py"}],
        },
        "environment": {
            "dependency_lock": {
                "path": "workload.lock",
                "sha256": file_sha256(root / "workload.lock"),
            },
            "distribution_versions": inventory,
        },
        "data": {
            "environment": "tiny-dag-v1",
            "kind": "synthetic",
            "generator_sha256": file_sha256(root / "src/world.py"),
        },
        "reproducibility": {"level": "seeded", "seed": seed},
        "scientific_parameters": {
            "seed": seed,
            "protocol": protocol,
            "mode": mode,
            "protocol_sha256": file_sha256(root / "protocol.json"),
        },
        "outputs": {"required": ["metrics.json", "trace.json", "records.zip"]},
        "evaluation": {
            "primary_metric": "false_promotions",
            "acceptance": {
                "all": [
                    {
                        "metric": "false_promotions",
                        "operator": "==",
                        "threshold": gates["invalid_promotions_C_D"],
                    },
                    {
                        "metric": "duplicates_d",
                        "operator": "==",
                        "threshold": gates["duplicate_evaluations_D"],
                    },
                    {
                        "metric": "recovery_d",
                        "operator": "==",
                        "threshold": gates["recovery_D"],
                    },
                ]
            },
            "review": {
                "protocol": "expcon-review-v1",
                "policy": "unanimous",
                "evidence_kind": "empirical",
                "study": "prospective" if mode == "confirmation" else "exploratory",
                "artifacts": ["trace.json"],
                "verifiers": [checker],
                "fixtures": [
                    {
                        "id": "world",
                        "partition": "development"
                        if mode == "development"
                        else "confirmation",
                        **pin,
                    }
                ],
                "gates": ["duplicates_d", "recovery_d"],
                "proxies": ["completed_arms"],
            },
        },
    }
    return contract, fixture


def collect(service, ref, fixture):
    run_id = execute(service, ref)
    service.validate(ref)
    if service.status(run_id)["state"] != "RESULTS_AVAILABLE":
        raise ValueError("Run failed")
    service.validate(ref)
    service.fetch(run_id)
    service.validate(ref)
    if not service.verify(run_id)["verified"]:
        raise ValueError("Evidence failed verification")
    service.validate(ref)
    decision = service.adjudicate(run_id)
    run = service.lifecycle.load_run(run_id)
    evidence = locate_evidence(service.root, run)
    trace = json.loads((evidence / "outputs/trace.json").read_text())
    if decision["independent_verification"] != "AGREED":
        raise ValueError(decision["details"]["review"])
    metrics = audit(trace, fixture)
    if observations(metrics) != decision["details"]["review"]["observations"]:
        raise ValueError("Independent report mismatch")
    if not service.result(run_id)["adjudication_current"]:
        raise ValueError("Stale benchmark result")
    row = {
        **metrics,
        "record_audit": crosscheck(evidence / "outputs/records.zip", trace),
        "run_id": run_id,
        "contract_hash": run.contract_hash,
        "bundle_id": run.bundle_id,
        "trace_sha256": file_sha256(evidence / "outputs/trace.json"),
        "records_sha256": file_sha256(evidence / "outputs/records.zip"),
        "evidence_id": decision["details"]["evidence_id"],
        **{
            key: decision[key]
            for key in [
                "execution_status",
                "contract_status",
                "evidence_status",
                "independent_verification",
                "scientific_verdict",
            ]
        },
    }
    return row, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=["development", "confirmation", "replication"],
        default="development",
    )
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    root = args.workspace.resolve()
    protocol = json.loads(PROTOCOL.read_text())
    mode = args.mode
    dev = protocol["development_seeds"]
    confirmation = protocol["confirmation_seeds"]
    if set(dev) & set(confirmation) or len(set(confirmation)) != len(confirmation):
        raise ValueError("Overlapping seed partitions")
    if mode == "confirmation" and subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=REPO
    ):
        raise ValueError("Confirmation requires a recorded source revision")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=REPO, text=True
    ).strip()
    checker = setup(root)
    service = ExperimentService(root)
    plans = []
    for seed in dev if mode == "development" else confirmation:
        contract, fixture = registration(root, seed, protocol, checker, mode)
        ref = freeze(service, contract)
        plans.append((ref, fixture))
    # Every seed is frozen, bundled and verified before observing the first comparison.
    record = {
        "mode": mode,
        "source_commit": revision,
        "version": expcon.__version__,
        "python": sys.version.split()[0],
        "protocol_sha256": file_sha256(PROTOCOL),
        "checker": checker,
        "harness": {path.name: file_sha256(path) for path in sorted(HERE.glob("*.py"))},
        "rows": [],
    }
    public = root / "report"
    (public / "traces").mkdir(parents=True)
    atomic_json(
        public / "registration.json",
        {
            **record,
            "plans": [service.inspect(ref)["identity"]["identity"] for ref, _ in plans],
        },
        replace=False,
    )
    for ref, fixture in plans:
        row, trace = collect(service, ref, fixture)
        atomic_json(public / "traces" / f"{row['seed']}.json", trace, replace=False)
        record["rows"].append(row)
        atomic_json(root / "progress.json", record)
        print(row["seed"], row["run_id"], row["scientific_verdict"], flush=True)
    record.update(summarize(record["rows"], protocol))
    atomic_json(public / "report.json", record, replace=False)


if __name__ == "__main__":
    main()
