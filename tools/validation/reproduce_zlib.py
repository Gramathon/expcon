"""Read the three sealed zlib outcomes without importing EXPCON or running a codec binary."""

import argparse
import base64
import hashlib
import json
import re
import zlib
from pathlib import Path

RECORDING = (
    Path(__file__).resolve().parents[2]
    / "src/expcon/resources/examples/rattle_zlib/recording.json"
)


def require(value, label):
    if not value:
        raise ValueError("Zlib reproduction mismatch in " + str(label))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(root, name, expected=None):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), name)
        return dict(pairs)

    path = root / name
    path.resolve().relative_to(root.resolve())
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 4 * 1024**2,
        name,
    )
    data = path.read_bytes()
    if expected is not None:
        require(digest(data) == expected, name)
    result = json.loads(data, object_pairs_hook=unique)
    json.dumps(result, allow_nan=False)
    return result


def evidence(workspace, arm, run_id, pins, mode):
    require(re.fullmatch("run-" + arm + "-[a-f0-9]+", run_id), arm)
    folder = workspace / ".expcon/runs" / run_id
    folder.resolve().relative_to(workspace)
    run = read(folder, "run.json")
    require(run["state"] == "ADJUDICATED" and run["backend"] == "local", arm)
    meta = run["metadata"]
    (seal,) = meta["evidence_seals"]
    selected = folder / "evidence_versions" / Path(meta["evidence_path"]).name
    selected.resolve().relative_to(folder.resolve())
    manifest = read(selected, "evidence_manifest.json", seal["manifest_sha256"])
    hashes = read(selected, "hashes.json", manifest["hashes_sha256"])["files"]
    actual = read(workspace, meta["adjudication_path"], meta["adjudication_sha256"])
    review = read(workspace, meta["review_path"], meta["review_sha256"])
    require(review == actual["details"]["review"], "review receipt")
    require(
        manifest["run_id"]
        == run["run_id"]
        == actual["run_id"]
        == review["run_id"]
        == run_id,
        arm,
    )
    require(
        manifest["experiment_id"]
        == run["experiment_id"]
        == actual["experiment_id"]
        == arm,
        arm,
    )
    require(
        manifest["evidence_id"]
        == review["evidence_id"]
        == seal["evidence_id"]
        == actual["details"]["evidence_id"],
        arm,
    )
    for key in ("contract_hash", "bundle_id"):
        require(manifest[key] == run[key] == review[key] == actual["details"][key], key)
    if mode == "live":
        for name in ("compress", "decompress"):
            path = folder / "bundle/source/codec" / name
            path.resolve().relative_to(folder.resolve())
            require(
                path.is_file()
                and not path.is_symlink()
                and path.stat().st_size <= 32 * 1024**2,
                name,
            )
            require(digest(path.read_bytes()) == pins[name], name)

    def sealed(name):
        return read(selected, name, hashes[name])

    return (
        sealed("resolved_contract.json"),
        sealed("outputs/stream.json"),
        sealed("outputs/metrics.json"),
        actual,
    )


def measure(arm, raw, receipt, metrics):
    stream = base64.b64decode(receipt["stream_b64"], validate=True)
    require(stream[:2] == bytes.fromhex("789c"), "level 6 header")
    # Read raw DEFLATE. Check the wrapper separately, including its exact length.
    body = zlib.decompressobj(-15)
    restored = body.decompress(stream[2:], len(raw) + 1)
    require(body.eof and not body.unconsumed_tail and restored == raw, "raw payload")
    trailer = zlib.adler32(raw).to_bytes(4, "big")
    complete = body.unused_data == trailer
    require(body.unused_data == (trailer[:-1] if arm == "truncated" else trailer), arm)
    require(receipt["input_sha256"] == digest(raw), "source")
    require(
        type(receipt["decoder_exit"]) is int
        and receipt["decoder_exit"] == (0 if complete else 2),
        "decoder exit",
    )
    require(
        receipt["decoded_sha256"] == digest(raw if complete else b""), "decoder output"
    )
    saving = len(raw) - len(stream)
    require(
        metrics == {"estimated_saving": saving, "prefix_matches": 1},
        "proxy measurements",
    )
    return stream, saving if complete else None


def verify(workspace):
    workspace = workspace.resolve()
    capture = read(RECORDING.parent, RECORDING.name)
    history = read(workspace, ".expcon/research_history.json")
    log = b"".join(b"node=%d tick=%03d ok\n" % (tick % 4, tick) for tick in range(128))
    inputs = {"truncated": log, "tiny": b"OK\n", "complete": log}
    mode = history["proposals"][0]["mode"]
    require(mode in ("live", "recorded"), "mode")
    results, streams = [], {}
    for arm, idea, decision in zip(
        inputs, history["proposals"], history["decisions"], strict=True
    ):
        (run_id,) = decision["referenced_runs"]
        require(idea["arm"] == arm and idea["mode"] == mode, "proposal")
        contract, receipt, metrics, actual = evidence(
            workspace, arm, run_id, capture["rattle"]["sha256"], mode
        )
        params = contract["scientific_parameters"]
        require(
            params["arm"] == arm
            and params["mode"] == mode
            and params["input"].encode("ascii") == inputs[arm],
            "input",
        )
        require(
            contract["data"]["environment"] == capture["protocol"] == "rattle-zlib-v1",
            "protocol",
        )
        require(
            params["rattle"] == capture["rattle"]
            and receipt == capture["records"][arm],
            "capture",
        )
        require(
            (params["recording"] == receipt)
            if mode == "recorded"
            else "recording" not in params,
            "mode",
        )
        require(
            contract["evaluation"]["acceptance"]
            == {"metric": "saved_bytes", "operator": ">", "threshold": 0},
            "rule",
        )
        streams[arm], saving = measure(arm, inputs[arm], receipt, metrics)
        review = actual["details"]["review"]
        if saving is None:
            verdict, status = "INCONCLUSIVE", "QUARANTINED"
            require(
                review["reasons"] == ["strict_zlib:TRUNCATED_STREAM"]
                and "observations" not in review,
                arm,
            )
        else:
            verdict, status = ("SUPPORTED" if saving > 0 else "NOT_SUPPORTED"), "AGREED"
            require(review["observations"] == {"saved_bytes": saving}, arm)
        require(
            actual["execution_status"] == "COMPLETED"
            and actual["contract_status"] == "COMPLIANT"
            and actual["evidence_status"] == "VERIFIED",
            arm,
        )
        require(
            actual["scientific_verdict"] == verdict == decision["interpretation"], arm
        )
        require(actual["independent_verification"] == review["status"] == status, arm)
        results.append(
            {
                "arm": arm,
                "input_bytes": len(inputs[arm]),
                "stream_bytes": len(streams[arm]),
                "saved_bytes": saving,
                "verdict": verdict,
            }
        )
    require(streams["truncated"] == streams["complete"][:-1], "intervention")
    require(
        [r["verdict"] for r in results]
        == ["INCONCLUSIVE", "NOT_SUPPORTED", "SUPPORTED"],
        "predictions",
    )
    return {
        "status": "PASS",
        "mode": mode,
        "protocol": capture["protocol"],
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    print(json.dumps(verify(parser.parse_args().workspace), indent=2))
