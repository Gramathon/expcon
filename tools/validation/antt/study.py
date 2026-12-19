"""Run the optional E14 AnTT experiment. Never auto-download or install a tool."""

from __future__ import annotations

import argparse
import copy
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from expcon import __file__ as expcon_file
from expcon import __version__
from expcon.demo import GRAPH, execute, freeze
from expcon.evidence.collection import locate_evidence
from expcon.hashing.digest import file_sha256, sha256_bytes
from expcon.service.controller import ExperimentService
from expcon.util.json_io import atomic_json
from expcon.verification.policy import provision

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parents[2] / "docs/validation/antt-protocol.md"
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
LOCK = "c8c347f6a3fadb2ff47ae90d5407c86db8d345a13157a2f02df9d7765ea49447"
THEOREM = "routes.balance"


def programs():
    proof = (HERE / "claim.antt").read_text(encoding="utf-8")
    alternative = proof.replace("two) eight\n", "two) (next eight)\n")
    inputs = {
        "P": proof,
        "N": alternative,
        "S": alternative.replace("↦ fifteen ]", "↦ next fifteen ]").replace(
            "balance i = fifteen", "balance i = next fifteen"
        ),
        "H": proof.replace("balance i = fifteen", "balance i = ?unfinished"),
    }
    if len(set(inputs.values())) != 4:
        raise ValueError("Expected four distinct inputs")
    return inputs


def setup(root, source, binaries):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True).strip()

    if (
        git("rev-parse", "HEAD") != UPSTREAM
        or git("status", "--porcelain", "--", "antt")
        or file_sha256(source / "antt/Cargo.lock") != LOCK
    ):
        raise ValueError("Use the exact clean upstream AnTT revision")
    tools = {}
    for name in ("antt", "antt-core"):
        binary = binaries / name
        if not binary.is_file() or binary.is_symlink():
            raise ValueError("Expected a local reviewed binary for " + name)
        tools[name] = {"path": str(binary), "sha256": file_sha256(binary)}
    root.mkdir(parents=True, exist_ok=False)
    (root / ".venv").symlink_to(sys.prefix, target_is_directory=True)
    (root / "pyproject.toml").write_text('[project]\nname="antt-probe"\nversion="1"\n')
    (root / "workload.lock").write_text(
        'version=1\nrequires-python=">=3.10"\n[[package]]\nname="antt-probe"\n'
        'version="1"\nsource={virtual="."}\ndependencies=[]\n'
    )
    shutil.copyfile(HERE / "emit.py", root / "emit.py")
    inputs = programs()
    hashes = {key: sha256_bytes(text.encode()) for key, text in inputs.items()}
    specification = inputs["P"].split("\nbalance i = ")[0]
    target = {
        "theorem": THEOREM,
        "tools": tools,
        "proof_sha256": hashes["P"],
        "project_sha256": file_sha256(HERE / "project.json"),
        "specification_sha256": sha256_bytes(specification.encode()),
        "permitted_inputs": sorted(hashes.values()),
    }
    fixture = root / "target.json"
    atomic_json(fixture, {"pinned": target}, replace=False)
    program = provision(root, HERE / "reviewer.py", verifier_id="antt", version="v1")
    review = {
        "protocol": "expcon-review-v1",
        "policy": "unanimous",
        "study": "exploratory",
        "evidence_kind": "empirical",
        "artifacts": ["candidate.json"],
        "fixtures": [
            {"id": "target", "partition": "development", **provision(root, fixture)}
        ],
        "verifiers": [{**program, "timeout_seconds": 30}],
    }
    return inputs, target, review


def controller_revision():
    """Use the reviewed checkout and its editable install for this pilot."""
    repo = HERE.parents[2]
    if not Path(expcon_file).resolve().is_relative_to(repo / "src/expcon"):
        raise ValueError("Run from this checkout with uv sync --locked")
    if subprocess.check_output(
        [
            "git",
            "status",
            "--porcelain",
            "--",
            "src/expcon",
            "tools/validation/antt",
            "docs/validation/antt-protocol.md",
            "uv.lock",
        ],
        cwd=repo,
    ):
        raise ValueError("Use a clean controller and pilot checkout")
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()


def contract(root, name, proof, review):
    return {
        "schema_version": 2,
        "bundle_identity_algorithm": "expcon-bundle-v3",
        "experiment": {"id": "E14_" + name, "version": "v001", "title": "AnTT probe"},
        "hypothesis": {
            "statement": "The named artifact passes both checks for the registered 1+2+2+2+8=15 target."
        },
        "source": {"repository": "."},
        "execution": {
            "allowed_backends": ["local"],
            "max_runtime_seconds": 30,
            "stages": [{"id": "propose", "entrypoint": "emit.py"}],
        },
        "environment": {
            "dependency_lock": {
                "path": "workload.lock",
                "sha256": file_sha256(root / "workload.lock"),
            }
        },
        "data": {"kind": "synthetic", "environment": "tiny-dag-v1"},
        "scientific_parameters": {
            "case": name,
            "proof": proof,
            "protocol_sha256": file_sha256(PROTOCOL),
        },
        "evaluation": {
            "primary_metric": "accepted_target",
            "acceptance": {
                "metric": "accepted_target",
                "operator": "==",
                "threshold": 1,
            },
            "review": review,
        },
        "outputs": {"required": ["candidate.json", "metrics.json"]},
        "reproducibility": {"level": "functional"},
    }


def audit_tools(proof, tools):
    """Second invocation outside EXPCON. Retain output for statement inspection."""
    with tempfile.TemporaryDirectory() as name:
        cwd = Path(name)
        (cwd / "src").mkdir()
        (cwd / "cache").mkdir()
        (cwd / "src/Lib.antt").write_text(proof, encoding="utf-8")
        shutil.copyfile(HERE / "project.json", cwd / "antt-project.json")

        def invoke(tool, *arguments):
            path = Path(tools[tool]["path"])
            if file_sha256(path) != tools[tool]["sha256"]:
                raise ValueError("Tool bytes changed")
            proc = subprocess.run(
                [path, *arguments],
                cwd=cwd,
                env={"ANTT_CACHE_DIR": str(cwd / "cache"), "HOME": name},
                timeout=15,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            return {
                "exit": proc.returncode,
                "stdout": proc.stdout.replace(name, "<project>"),
                "stderr": proc.stderr.replace(name, "<project>"),
            }

        result = {"check": invoke("antt", "check", "src")}
        if result["check"]["exit"] == 0:
            result["core"] = invoke(
                "antt-core", "--kernel", "both", "--show", THEOREM, "cache"
            )
        return result


def collect(service, ref, target):
    run_id = execute(service, ref)
    service.validate(ref)
    if service.status(run_id)["state"] != "RESULTS_AVAILABLE":
        raise ValueError("Execution failure")
    service.validate(ref)
    service.fetch(run_id)
    service.validate(ref)
    if not service.verify(run_id)["verified"]:
        raise ValueError("Invalid evidence")
    service.validate(ref)
    result = service.adjudicate(run_id)
    service.validate(ref)
    if not service.result(run_id)["adjudication_current"]:
        raise ValueError("Stale decision")
    run = service.lifecycle.load_run(run_id)
    evidence = locate_evidence(service.root, run)
    artifact = evidence / "outputs/candidate.json"
    proof = json.loads(artifact.read_bytes())["proof"]
    review = result["details"]["review"]
    return {
        "run_id": run_id,
        "bundle_id": run.bundle_id,
        "contract_hash": run.contract_hash,
        "evidence_id": review["evidence_id"],
        "review_sha256": run.metadata["review_sha256"],
        "artifact_sha256": file_sha256(artifact),
        "proof_sha256": sha256_bytes(proof.encode()),
        "specification_sha256": sha256_bytes(proof.split("\nbalance i = ")[0].encode()),
        "inputs_sha256": review.get("inputs_sha256"),
        "observations": review.get("observations"),
        "checks": review["checks"],
        "review_reasons": review["reasons"],
        "direct": audit_tools(proof, target["tools"]),
        **{
            key: result[key]
            for key in (
                "execution_status",
                "contract_status",
                "evidence_status",
                "independent_verification",
                "scientific_verdict",
            )
        },
    }


def pin_controls(root, target, proof):
    controls = {}
    for reason in ("TOOL_PIN_MISMATCH", "TOOL_MISSING"):
        altered = copy.deepcopy(target)
        if reason == "TOOL_PIN_MISMATCH":
            altered["tools"]["antt-core"]["sha256"] = "0" * 64
        else:
            altered["tools"]["antt"]["path"] = str(root / "absent")
        request = {
            "protocol": "expcon-review-v1",
            "fixtures": {"target": {"cases": {"pinned": altered}}},
            "artifacts": {"candidate.json": {"proof": proof}},
            "parameters": {"proof": proof},
        }
        output = subprocess.check_output(
            [sys.executable, "-I", "-S", "-B", HERE / "reviewer.py"],
            input=json.dumps(request).encode(),
            cwd=root,
            env={},
            timeout=30,
        )
        controls[reason] = json.loads(output)
    return controls


def study(root, source, binaries):
    revision = controller_revision()
    inputs, target, review = setup(root, source, binaries)
    service = ExperimentService(root)
    refs = {
        case: freeze(service, contract(root, case, text, review))
        for case, text in inputs.items()
    }
    identities = {
        case: service.validate(ref)["contract_hash"] for case, ref in refs.items()
    }
    report = {
        "version": __version__,
        "controller_source_commit": revision,
        "python": platform.python_version(),
        "platform": [platform.system(), platform.machine()],
        "controller_lock_sha256": file_sha256(HERE.parents[2] / "uv.lock"),
        "upstream": UPSTREAM,
        "cargo_lock_sha256": LOCK,
        "theorem": THEOREM,
        "commands": [
            ["antt", "check", "src"],
            ["antt-core", "--kernel", "both", "--show", THEOREM, "cache"],
        ],
        "protocol_sha256": file_sha256(PROTOCOL),
        "tools": {k: t["sha256"] for k, t in target["tools"].items()},
        "files": {
            filename: file_sha256(HERE / filename)
            for filename in (
                "claim.antt",
                "project.json",
                "reviewer.py",
                "emit.py",
                "study.py",
            )
        },
        "specification_sha256": target["specification_sha256"],
        "target_sha256": target["proof_sha256"],
        "frozen": identities,
        "assumptions": {
            "path": [0, 2, 3, 4, 5],
            "edge_costs": [1, 2, 2, 2],
            "saving": 8,
            "baseline": 15,
            "optional_axioms": [],
            "native_extensions": [],
            "domain": "Closed equation on unary natural numbers",
        },
        "trusted": [
            "Reviewed source, encoding and experiment-to-statement mapping",
            "AnTT elaboration, core printer, cache serialization and both kernels",
            "Pinned executables, Rust build chain, dependencies, OS and local operator",
        ],
    }
    edges = {(a, b): c for a, b, c in GRAPH["edges"]}
    route = report["assumptions"]["path"]
    if [edges[pair] for pair in zip(route, route[1:])] != report["assumptions"][
        "edge_costs"
    ] or edges[0, 5] != report["assumptions"]["baseline"]:
        raise ValueError("Public demo no longer matches the registered assumptions")
    atomic_json(root / "registration.json", report, replace=False)
    rows = {}
    for case, ref in refs.items():
        rows[case] = collect(service, ref, target)
        atomic_json(root / (case + ".json"), rows[case], replace=False)
    report["cases"] = rows
    report["controls"] = pin_controls(root, target, inputs["P"])
    atomic_json(root / "report.json", report, replace=False)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    args = parser.parse_args()
    recorded = study(
        args.workspace.resolve(), args.rattle.resolve(), args.bin_dir.resolve()
    )
    print(
        json.dumps({k: r["scientific_verdict"] for k, r in recorded["cases"].items()})
    )
