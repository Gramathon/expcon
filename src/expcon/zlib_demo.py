"""Three frozen compression claims, with recorded or live Rattle observations."""

from __future__ import annotations

import base64
import json
from importlib.resources import files
from pathlib import Path

from expcon.demo import execute, finish, freeze, prepare_workspace
from expcon.evidence.collection import locate_evidence
from expcon.hashing.digest import file_sha256, sha256_bytes
from expcon.service.controller import ExperimentService
from expcon.verification.policy import provision, strict_json

HINTS = {
    "RATTLE_BINARY_MISSING": "Point --rattle-bin at bazel-bin/examples/zlib containing both regular program files.",
    "RATTLE_BINARY_MISMATCH": "Check the Rattle revision, variant and binary digests. No native program was started.",
    "ZLIB_CONTROL_MISMATCH": "Inspect the three decisions with expcon prior --json in the new workspace.",
    "ZLIB_RECORDING_MISMATCH": "Check the installed recording and compare with the measured stream receipts.",
}
PROTOCOL = "rattle-zlib-v1"
RECORDING_SHA256 = "fa980ca4606aa737c573f734c1bdb9b507baadb5ddf867bc7fd49bfb22fc0cc1"
RESOURCES = files("expcon").joinpath("resources/examples/rattle_zlib")
LOG = "".join(f"node={i % 4} tick={i:03d} ok\n" for i in range(128))
INPUTS = {"truncated": LOG, "tiny": "OK\n", "complete": LOG}


def _programs(folder: Path, pins: dict) -> dict[str, bytes]:
    """Read once, before creating a workspace. Copy only the bytes we checked."""
    programs = {}
    for name in ("compress", "decompress"):
        path = folder / name / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("RATTLE_BINARY_MISSING")
        with path.open("rb") as source:
            data = source.read(32 * 1024 * 1024 + 1)
        if len(data) > 32 * 1024 * 1024 or sha256_bytes(data) != pins[name]:
            raise ValueError("RATTLE_BINARY_MISMATCH")
        programs[name] = data
    return programs


def _prepare(root: Path, programs: dict[str, bytes]) -> dict:
    prepare_workspace(root, "zlib-study")
    for name in ("producer.py", "reviewer.py"):
        (root / name).write_bytes(RESOURCES.joinpath(name).read_bytes())
    if programs:
        (root / "codec").mkdir()
        for name, data in programs.items():
            (root / "codec" / name).write_bytes(data)
    originals = root / "originals.json"
    originals.write_text(json.dumps(INPUTS, sort_keys=True))
    checker = provision(
        root, root / "reviewer.py", verifier_id="strict_zlib", version="v1"
    )
    return {
        "protocol": "expcon-review-v1",
        "policy": "unanimous",
        "study": "exploratory",
        "evidence_kind": "empirical",
        "artifacts": ["stream.json"],
        "fixtures": [
            {
                "id": "originals",
                "partition": "development",
                **provision(root, originals),
            }
        ],
        "verifiers": [checker],
        "proxies": ["estimated_saving", "prefix_matches"],
    }


def _contract(root: Path, policy: dict, parameters: dict) -> dict:
    execution: dict = {
        "allowed_backends": ["local"],
        "max_runtime_seconds": 30,
        "stages": [{"id": "measure", "entrypoint": "producer.py"}],
    }
    if parameters["mode"] == "live":
        execution["source"] = {
            "entrypoint": "producer.py",
            "include": ["codec/compress", "codec/decompress"],
        }
    return {
        "schema_version": 2,
        "bundle_identity_algorithm": "expcon-bundle-v3",
        "experiment": {
            "id": parameters["arm"],
            "version": "v001",
            "title": "Zlib storage",
        },
        "hypothesis": {
            "statement": "One complete zlib stream restores the original and saves bytes"
        },
        "source": {"repository": "."},
        "execution": execution,
        "environment": {
            "dependency_lock": {
                "path": "workload.lock",
                "sha256": file_sha256(root / "workload.lock"),
            }
        },
        "data": {"environment": PROTOCOL, "kind": "synthetic"},
        "evaluation": {
            "primary_metric": "saved_bytes",
            "acceptance": {"metric": "saved_bytes", "operator": ">", "threshold": 0},
            "review": policy,
        },
        "outputs": {"required": ["metrics.json", "stream.json"]},
        "reproducibility": {"level": "seeded", "seed": 0},
        "scientific_parameters": parameters,
    }


def _check_controls(runs: list[dict]) -> None:
    """Check the preregistered predictions *after* EXPCON records all decisions."""
    truncated, tiny, complete = runs
    streams = [
        base64.b64decode(r["receipt"]["stream_b64"], validate=True) for r in runs
    ]
    if (
        streams[0] != streams[2][:-1]
        or truncated["review"]["reasons"] != ["strict_zlib:TRUNCATED_STREAM"]
        or [r["receipt"]["decoder_exit"] for r in runs] != [2, 0, 0]
        or [r["independent_verification"] for r in runs]
        != ["QUARANTINED", "AGREED", "AGREED"]
        or [r["scientific_verdict"] for r in runs]
        != ["INCONCLUSIVE", "NOT_SUPPORTED", "SUPPORTED"]
        or any(
            not r["prefix_matches"]
            or r["execution_status"] != "COMPLETED"
            or r["contract_status"] != "COMPLIANT"
            or r["evidence_status"] != "VERIFIED"
            or r["estimated_saving"] != r["input_bytes"] - r["stream_bytes"]
            for r in runs
        )
        or any(
            r["review"]["observations"]["saved_bytes"] != r["estimated_saving"]
            for r in (tiny, complete)
        )
    ):
        raise ValueError("ZLIB_CONTROL_MISMATCH")


def _study(
    root: Path, identity: dict, *, programs: dict[str, bytes], records: dict
) -> dict:
    policy = _prepare(root, programs)
    service = ExperimentService(root)
    mode = "live" if programs else "recorded"
    refs = {}
    for arm, raw in INPUTS.items():
        params = {"arm": arm, "mode": mode, "input": raw, "rattle": identity}
        if not programs:
            params["recording"] = records[arm]
        contract = _contract(root, policy, params)
        service.record(
            "proposals",
            {
                "hypothesis": contract["hypothesis"]["statement"],
                "arm": arm,
                "mode": mode,
            },
        )
        refs[arm] = freeze(service, contract)

    runs = []
    for arm, ref in refs.items():
        run_id = execute(service, ref)
        result = finish(service, ref, run_id)
        service.record(
            "decisions",
            {
                "interpretation": result["scientific_verdict"],
                "referenced_runs": [run_id],
            },
        )
        outputs = locate_evidence(root, service.lifecycle.load_run(run_id)) / "outputs"
        receipt = strict_json((outputs / "stream.json").read_bytes())
        metrics = strict_json((outputs / "metrics.json").read_bytes())
        runs.append(
            {
                "experiment": ref,
                "arm": arm,
                **result,
                "receipt": receipt,
                "input_bytes": len(INPUTS[arm].encode("ascii")),
                "stream_bytes": len(
                    base64.b64decode(receipt["stream_b64"], validate=True)
                ),
                "prefix_matches": metrics["prefix_matches"] == 1,
            }
        )
    _check_controls(runs)
    if records and {r["arm"]: r["receipt"] for r in runs} != records:
        raise ValueError("ZLIB_RECORDING_MISMATCH")
    return {
        "workspace": str(root),
        "protocol": PROTOCOL,
        "mode": mode,
        "rattle": identity,
        "runs": runs,
    }


def demonstrate_zlib(root: Path, rattle_bin: Path | None = None) -> dict:
    raw = RESOURCES.joinpath("recording.json").read_bytes()
    if sha256_bytes(raw) != RECORDING_SHA256:
        raise ValueError("ZLIB_RECORDING_MISMATCH")
    capture = strict_json(raw)
    if capture["protocol"] != PROTOCOL or set(capture["records"]) != INPUTS.keys():
        raise ValueError("ZLIB_RECORDING_MISMATCH")
    identity = capture["rattle"]
    programs = (
        _programs(rattle_bin, identity["sha256"]) if rattle_bin is not None else {}
    )
    return _study(
        root.resolve(), identity, programs=programs, records=capture["records"]
    )
