"""Exercise the packaged recording, independent checks and native trust boundary."""

import base64
import hashlib
import json
import runpy
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import pytest
from click.testing import CliRunner

from expcon import zlib_demo
from expcon.cli import main
from expcon.service.controller import ExperimentService

ROOT = Path(__file__).resolve().parents[2]
REPRODUCE = ROOT / "tools/validation/reproduce_zlib.py"
EXAMPLE = ROOT / "src/expcon/resources/examples/rattle_zlib"


def test_packaged_recording_and_independent_reader(tmp_path):
    workspace = tmp_path / "recorded"
    args = ["demo", "rattle-zlib", "--workspace", str(workspace), "--json"]
    cli = CliRunner()
    result = cli.invoke(main, args)
    assert result.exit_code == 0, result.output
    report = json.loads(result.output)
    assert report["mode"] == "recorded"
    assert not (workspace / "codec").exists()
    truncated, tiny, complete = report["runs"]
    assert truncated["review"]["reasons"] == ["strict_zlib:TRUNCATED_STREAM"]
    assert truncated["prefix_matches"]
    assert truncated["estimated_saving"] == complete["estimated_saving"] + 1
    assert tiny["review"]["observations"]["saved_bytes"] < 0
    assert complete["review"]["observations"]["saved_bytes"] > 0
    service = ExperimentService(workspace)
    for row in report["runs"]:
        assert service.result(row["run_id"])["adjudication_current"]
        assert row["reproducibility"] == "NOT_EVALUATED"
        assert row["review"]["declared_evidence_kind"] == "empirical"

    replay = json.loads(
        subprocess.check_output(
            [sys.executable, "-I", "-S", "-O", str(REPRODUCE), str(workspace)]
        )
    )
    assert replay["status"] == "PASS"
    assert [r["verdict"] for r in replay["results"]] == [
        "INCONCLUSIVE",
        "NOT_SUPPORTED",
        "SUPPORTED",
    ]
    published = json.loads(
        (ROOT / "docs/validation/rattle-zlib-results.json").read_bytes()
    )
    assert published["protocol"] == report["protocol"] == replay["protocol"]
    assert (
        published["rattle"]["build_log_checks"]["binary_sha256"]
        == report["rattle"]["sha256"]
    )
    assert (
        published["source_sha256"][str((EXAMPLE / "recording.json").relative_to(ROOT))]
        == zlib_demo.RECORDING_SHA256
    )
    for observed, saved in zip(replay["results"], published["outcomes"], strict=True):
        assert observed == {field: saved[field] for field in observed}
    assert cli.invoke(main, args).exit_code != 0

    # Mutate disposable copies only. Even a re-hashed false promotion must fail replay.
    check = runpy.run_path(str(REPRODUCE))["verify"]
    damaged = tmp_path / "damaged"
    shutil.copytree(workspace / ".expcon", damaged / ".expcon", symlinks=True)
    evidence = damaged / ".expcon/runs" / complete["run_id"] / "evidence_versions"
    (stream,) = evidence.glob("*/outputs/stream.json")
    stream.write_bytes(b"{}")
    with pytest.raises(ValueError, match="stream.json"):
        check(damaged)
    forged = tmp_path / "forged"
    shutil.copytree(workspace / ".expcon", forged / ".expcon", symlinks=True)
    run_path = forged / ".expcon/runs" / tiny["run_id"] / "run.json"
    run = json.loads(run_path.read_bytes())
    path = forged / run["metadata"]["adjudication_path"]
    actual = json.loads(path.read_bytes())
    actual["scientific_verdict"] = "SUPPORTED"
    path.write_text(json.dumps(actual))
    run["metadata"]["adjudication_sha256"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()
    run_path.write_text(json.dumps(run))
    with pytest.raises(ValueError, match="tiny"):
        check(forged)
    assert check(workspace) == replay


def test_live_never_falls_back_or_runs_an_unpinned_file(tmp_path):
    workspace = tmp_path / "live"
    cli = CliRunner()
    args = [
        "demo",
        "--workspace",
        str(workspace),
        "--rattle-bin",
        str(tmp_path),
        "--json",
    ]
    assert cli.invoke(main, args).exit_code == 2
    args.insert(1, "rattle-zlib")
    missing = cli.invoke(main, args)
    assert (
        missing.exit_code
        and json.loads(missing.output)["code"] == "RATTLE_BINARY_MISSING"
    )
    installed = tmp_path / "compress/compress"
    installed.parent.mkdir()
    marker = tmp_path / "unsafe"
    installed.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
    installed.chmod(0o700)
    changed = cli.invoke(main, args)
    assert (
        changed.exit_code
        and json.loads(changed.output)["code"] == "RATTLE_BINARY_MISMATCH"
    )
    assert not workspace.exists() and not marker.exists()


def test_corrupted_recording_blocks_before_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(zlib_demo, "RECORDING_SHA256", "0" * 64)
    workspace = tmp_path / "replay"
    with pytest.raises(ValueError, match="ZLIB_RECORDING_MISMATCH"):
        zlib_demo.demonstrate_zlib(workspace)
    assert not workspace.exists()


def test_bundled_program_rechecked_before_native_execution(tmp_path):
    # A Python test double exercises operational errors, never the published data.
    live = runpy.run_path(str(EXAMPLE / "producer.py"))["live"]
    pins = {}
    for name, status in (("compress", 0), ("decompress", 1)):
        program = f"#!{sys.executable}\nraise SystemExit({status})\n".encode()
        (tmp_path / name).write_bytes(program)
        pins[name] = hashlib.sha256(program).hexdigest()
    spec = {"arm": "tiny", "rattle": {"sha256": pins, "level": 6}}
    with pytest.raises(subprocess.CalledProcessError):
        live(tmp_path, spec, b"OK\n")
    (tmp_path / "decompress").write_bytes(b"changed")
    with pytest.raises(ValueError, match="RATTLE_BINARY_MISMATCH"):
        live(tmp_path, spec, b"OK\n")


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        ("trailer", "INVALID_STREAM"),
        ("junk", "TRAILING_BYTES"),
        ("concatenated", "TRAILING_BYTES"),
        ("overflow", "EXCESS_OUTPUT"),
        ("substitution", "PAYLOAD_MISMATCH"),
        ("exit", "DECODER_DISAGREEMENT"),
        ("digest", "DECODER_DISAGREEMENT"),
        ("recording", "RECORDING_MISMATCH"),
        ("input", "INPUT_MISMATCH"),
        ("no_intervention", "INTERVENTION_MISSING"),
    ],
)
def test_strict_reviewer_rejects_invalid_controls(failure, reason):
    # Unit-level malformed examples made with Python, independently of the recording.
    review = runpy.run_path(str(EXAMPLE / "reviewer.py"))["review"]
    raw = b"OK\n"
    body = {"overflow": b"a" * 100000, "substitution": b"NO\n"}.get(failure, raw)
    stream = zlib.compress(body)
    if failure == "trailer":
        stream = stream[:-1] + bytes([stream[-1] ^ 1])
    stream += {"junk": b"x", "concatenated": stream}.get(failure, b"")
    receipt = {
        "input_sha256": "" if failure == "input" else hashlib.sha256(raw).hexdigest(),
        "stream_b64": base64.b64encode(stream).decode(),
        "decoder_exit": False if failure == "exit" else 0,
        "decoded_sha256": ""
        if failure == "digest"
        else hashlib.sha256(body).hexdigest(),
    }
    arm = "truncated" if failure == "no_intervention" else "tiny"
    request = {
        "parameters": {
            "mode": "recorded",
            "recording": {} if failure == "recording" else receipt,
            "arm": arm,
            "input": raw.decode(),
        },
        "artifacts": {"stream.json": receipt},
        "fixtures": {"originals": {"cases": {arm: raw.decode()}}},
    }
    assert review(request) == {"decision": "REJECT", "reason": reason}
