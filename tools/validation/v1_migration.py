"""Create a disposable v1 run with the prior wheel, then check it without rewriting history."""

import argparse
import json
import sys
from pathlib import Path

from expcon import __version__
from expcon.bundle.bundle import BundleVerifier
from expcon.contract.operations import diff_experiment
from expcon.evidence.collection import locate_evidence
from expcon.evidence.evidence import EvidenceVerifier
from expcon.hashing.digest import file_sha256
from expcon.service import operations
from expcon.service.controller import ExperimentService

REF = "experiments/migration"
CONTRACT = {
    "schema_version": 1,
    "bundle_identity_algorithm": "expcon-bundle-v3",
    "experiment": {"id": "MIGRATION", "version": "v001", "title": "Compatibility"},
    "hypothesis": {"statement": "The reference returns a positive signal."},
    "source": {"repository": "."},
    "execution": {
        "allowed_backends": ["local"],
        "stages": [{"id": "control", "entrypoint": "run.py"}],
    },
    "environment": {"dependency_lock": "workload.lock"},
    "evaluation": {
        "primary_metric": "signal",
        "acceptance": {"metric": "signal", "operator": ">", "threshold": 0},
    },
    "outputs": {"required": ["metrics.json"]},
    "reproducibility": {"level": "functional"},
}


def identity(service):
    inspected = service.inspect(REF)
    validated = service.validate(REF)
    lock = inspected["identity"]
    if (
        not inspected["frozen"]
        or diff_experiment(service.root / REF)["divergence_detected"]
    ):
        raise ValueError("Frozen v1 contract drift")
    service.validate(REF)
    bundle_id = lock["identity"]["bundle_id"]
    if (
        BundleVerifier(
            service.root / REF / "bundle", expected_bundle_id=bundle_id
        ).verify()["status"]
        != "PASS"
    ):
        raise ValueError("Historical bundle mismatch")
    return {
        **{
            k: validated[k]
            for k in ("contract_hash", "scientific_hash", "execution_hash")
        },
        "bundle_id": bundle_id,
    }


def inventory(root):
    return {
        str(p.relative_to(root)): file_sha256(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and p != root / "baseline.json"
    }


def create(root):
    root.mkdir(parents=True, exist_ok=False)
    (root / "pyproject.toml").write_text('[project]\nname="migration"\nversion="1"\n')
    (root / ".venv").symlink_to(sys.prefix, target_is_directory=True)
    (root / "workload.lock").write_text(
        'version=1\nrequires-python=">=3.10"\n[[package]]\nname="migration"\n'
        'version="1"\nsource={virtual="."}\ndependencies=[]\n'
    )
    (root / "run.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        'out=Path(sys.argv[sys.argv.index("--output-root")+1])\n'
        """(out/"metrics.json").write_text('{"signal":1}')\n"""
    )
    service = ExperimentService(root)
    service.init(REF, CONTRACT)
    service.inspect(REF)
    service.validate(REF)
    candidate = service.preflight(REF)
    service.validate(REF)
    service.freeze(REF, candidate["candidate_id"])
    service.validate(REF)
    service.bundle(REF)
    identities = identity(service)
    service.validate(REF)
    execution = operations.run(root, root / REF, "local", None, "none", (), (), True)
    if execution["status"] != "COMPLETED":
        raise ValueError(execution)
    run_id = execution["run_id"]
    service.validate(REF)
    service.fetch(run_id)
    service.validate(REF)
    if not service.verify(run_id)["verified"]:
        raise ValueError("Baseline verification failed")
    service.validate(REF)
    result = service.adjudicate(run_id)
    if result["scientific_verdict"] != "SUPPORTED":
        raise ValueError("Baseline verdict unexpected")
    record = {
        "version": __version__,
        "run_id": run_id,
        "identity": identities,
        "files": inventory(root),
    }
    (root / "baseline.json").write_text(json.dumps(record))
    return {"version": __version__, "identity": identities, "status": "CREATED"}


def check(root):
    service = ExperimentService(root)
    previous = json.loads((root / "baseline.json").read_text())
    if identity(service) != previous["identity"]:
        raise ValueError("Identity changed")
    service.validate(REF)
    run = service.lifecycle.load_run(previous["run_id"])
    check = EvidenceVerifier(
        locate_evidence(root, run),
        service.lifecycle.run_dir(run.run_id) / "bundle",
        expected_run=run,
    ).verify()
    if not check["verified"] or inventory(root) != previous["files"]:
        raise ValueError("Evidence failed or a historical file changed")
    return {
        "baseline": previous["version"],
        "candidate": __version__,
        "status": "PASS",
        "files_unchanged": len(previous["files"]),
        "identity": previous["identity"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "check"])
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            (create if args.action == "create" else check)(args.workspace.resolve()),
            indent=2,
        )
    )
