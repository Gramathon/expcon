"""Regression checks for version drift and immutable release payloads."""

import hashlib
import io
import json
import platform
import runpy
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VERSION = runpy.run_path(str(ROOT / "tools/release/version.py"))


def test_release_run_identity(request, record_testsuite_property):
    """Bind the actual test process and selected case count to the JUnit report."""
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
    ).strip()
    record_testsuite_property("source_commit", revision)
    record_testsuite_property("python", platform.python_version())
    record_testsuite_property("selected", len(request.session.items))


def test_export_omits_historical_workspaces_and_keeps_public_fixtures():
    archive = subprocess.check_output(
        ["git", "archive", "--worktree-attributes", "--format=tar", "HEAD"], cwd=ROOT
    )
    with tarfile.open(fileobj=io.BytesIO(archive)) as snapshot:
        files = {entry.name for entry in snapshot if entry.isfile()}
    assert not any(
        file.startswith((".expcon/", "examples/", "docs/recovery/")) for file in files
    )
    assert {
        "src/expcon/resources/examples/routes/producer.py",
        "src/expcon/resources/examples/cpu/model.py",
        "docs/validation/confirmation/report.json",
    } <= files


def test_version_gate_rejects_mismatches_and_syncs_rc(tmp_path):
    (tmp_path / "integrations/pi-expcon").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="0.2.0rc1"\n')
    for path in [
        tmp_path / "package.json",
        tmp_path / "integrations/pi-expcon/package.json",
    ]:
        path.write_text('{"version":"0.1.0"}')
    lock = tmp_path / "integrations/pi-expcon/package-lock.json"
    lock.write_text('{"version":"0.1.0","packages":{"":{"version":"0.1.0"}}}')
    with pytest.raises(ValueError, match="Version mismatch"):
        VERSION["check"](tmp_path)
    result = VERSION["check"](tmp_path, sync=True)
    assert result["tag"] == "v0.2.0-rc.1"
    assert result["prerelease"] is True
    assert VERSION["check"](tmp_path, tag=result["tag"]) == result
    with pytest.raises(ValueError, match="Tag must match"):
        VERSION["check"](tmp_path, tag="v0.2.0")
    contents = json.loads(lock.read_text())
    contents["packages"][""]["version"] = "0.2.0"
    lock.write_text(json.dumps(contents))
    with pytest.raises(ValueError, match="Version mismatch"):
        VERSION["check"](tmp_path)


@pytest.fixture
def release_inputs(tmp_path):
    release = tmp_path / "release"
    release.mkdir()
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "fixture.json").write_text('{"status":"PASS"}')
    current = VERSION["check"]()
    for name in [
        f"expcon-{current['python']}-py3-none-any.whl",
        f"expcon-{current['python']}.tar.gz",
        f"pi-expcon-{current['pi']}.tgz",
    ]:
        (release / name).write_bytes(b"test fixture, not a distribution")
    command = [
        sys.executable,
        str(ROOT / "tools/release/manifest.py"),
        str(release),
        str(evidence),
        "--tag",
        current["tag"],
    ]
    return release, evidence, command, current


def write(evidence, name, data):
    path = evidence / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def fixture_reports(release, evidence, command, current):
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    digest = hashlib.sha256(b"test fixture, not a distribution").hexdigest()
    binaries = {
        p.name: digest for p in release.iterdir() if not p.name.endswith(".tgz")
    }
    write(
        evidence,
        "python-dist/build-report.json",
        {
            "status": "PASS",
            "source_commit": sha,
            "builds": [binaries, binaries],
            "python": "3.12.13",
            "uv": "uv 0.12.5 (PRIVATE-DIAGNOSTICS)",
            "source_date_epoch": 1767225600,
        },
    )
    write(
        evidence,
        "pi-package/build-report.json",
        {
            "status": "PASS",
            "source_commit": sha,
            "builds": [digest, digest],
            "node": "v22.23.5",
            "npm": "10.9.9",
        },
    )
    version = current["python"]
    for label in ("3.10", "3.11", "3.12"):
        runtime = label + ".12"
        cases = [
            f'<testcase classname="tests.research.test_fake" name="test_e{i:02d}_fixture"/>'
            for i in range(1, 14)
        ]
        for test_file in sorted((ROOT / "tests").rglob("test_*.py")):
            module = ".".join(test_file.relative_to(ROOT).with_suffix("").parts)
            cases.append(f'<testcase classname="{module}" name="test_included"/>')
        suite = (
            f'<testsuite tests="{len(cases)}" errors="0" failures="0" skipped="0">'
            f'<properties><property name="source_commit" value="{sha}"/>'
            f'<property name="python" value="{runtime}"/>'
            f'<property name="selected" value="{len(cases)}"/></properties>'
            + "".join(cases)
            + "</testsuite>"
        )
        write(evidence, f"validation-{label}/junit.xml", suite)
        write(
            evidence,
            f"validation-{label}/coverage.json",
            {"totals": {"percent_covered": 79, "num_branches": 3}},
        )
        write(
            evidence,
            f"package-{label}/package-report.json",
            {
                "wheel_sha256": digest,
                "sdist_sha256": digest,
                "checks": [
                    {
                        "status": "PASS",
                        "sdist_installed": True,
                        "runtime_controls": {
                            "timeout": "TIMED_OUT",
                            "manual": "CANCELLED",
                        },
                        "python": label,
                        "events": [{"returncode": 0, "stderr": "PRIVATE-DIAGNOSTICS"}],
                        "runtime": {"python": runtime, "version": version},
                        "skill_version": version,
                        "zlib_demo": {
                            "independent_replay": "PASS",
                            "protocol": "rattle-zlib-v1",
                            "mode": "recorded",
                            "verdicts": ["INCONCLUSIVE", "NOT_SUPPORTED", "SUPPORTED"],
                            "seconds": 3,
                        },
                        "demo": {
                            "independent_replay": "PASS",
                            "decisions": [
                                ["QUARANTINED", "INCONCLUSIVE"],
                                ["AGREED", "SUPPORTED"],
                            ],
                            "seconds": 2,
                        },
                        "mcp": {
                            "transport": "stdio",
                            "status": "PASS",
                            "version": version,
                            "tool_schema": "expcon-tools-v2",
                            "tools": 34,
                        },
                    }
                ],
            },
        )

        def digest_file(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()

        study = {
            "status": "PASSED",
            "runtime": {"python": runtime + " (test fixture)"},
            "controller_source_manifest": {
                str(path.relative_to(ROOT)): digest_file(path)
                for path in (ROOT / "src/expcon").rglob("*.py")
            },
            "validation_harness_sha256": digest_file(
                ROOT / "tools/validation/run_study.py"
            ),
            "protocol_sha256": digest_file(
                ROOT / "tools/validation/workload/protocol.json"
            ),
            "runs": [{"run_id": str(i)} for i in range(6)],
        }
        path = f"cpu-study-{label}/studies/one/validation.json"
        write(evidence, path, study)
        write(
            evidence,
            f"cpu-study-{label}/independent.json",
            {
                "status": "PASS",
                "study_sha256": digest_file(evidence / path),
                "runs": [
                    {
                        "anchored": True,
                        "run_id": str(i),
                        "evidence_files_checked": 5,
                        "payload_files_checked": 1,
                        "independent_verdict": "SUPPORTED"
                        if i < 5
                        else "NOT_SUPPORTED",
                    }
                    for i in range(6)
                ],
            },
        )
    for prefix in ("", "sol-"):
        write(
            evidence,
            f"pi-package/{prefix}pi-integration.json",
            {
                "host": "Pi 1.5.2",
                "status": "PASS",
                "toolSchema": "expcon-tools-v2",
                "solPi": prefix,
                "wheelSha256": digest,
                "piSha256": digest,
                "recovery": "same idempotency keys retained run IDs",
                "corruption": "INVALID / INCONCLUSIVE",
                "results": [
                    {"verdict": v, "execution": "COMPLETED"}
                    for v in ("SUPPORTED", "NOT_SUPPORTED")
                ],
            },
        )
    write(
        evidence,
        "validation-3.12/replay.json",
        {
            "mode": "confirmation",
            "replay": "PASS",
            "scope": "public transcripts and scoring",
            "seeds": 12,
            "supported": 12,
            "not_supported": 0,
        },
    )


@pytest.mark.parametrize(
    "gate",
    [
        "arbitrary",
        "source",
        "builder",
        "wheel",
        "cpu",
        "cpu_interpreter",
        "cpu_source",
        "cpu_run",
        "cpu_harness",
        "cpu_protocol",
        "suite_interpreter",
        "suite_commit",
        "suite_missing_module",
        "suite_truncated",
        "install",
        "demo",
        "zlib_demo",
        "test",
        "pi",
        "replay",
        "scientific_missing",
        "scientific_just_a_claim",
    ],
)
def test_release_refuses_missing_or_negative_evidence(release_inputs, gate):
    release, evidence, command, _ = release_inputs
    if gate != "arbitrary":
        fixture_reports(*release_inputs)
    if gate == "source":
        write(evidence, "python-dist/build-report.json", {"status": "FAIL"})
    if gate == "builder":
        name = "pi-package/build-report.json"
        build = json.loads((evidence / name).read_text())
        write(evidence, name, {**build, "node": "PRIVATE-DIAGNOSTICS"})
    if gate == "wheel":
        next(release.glob("*.whl")).write_bytes(b"changed")
    if gate == "cpu":
        write(
            evidence, "cpu-study-3.11/studies/one/validation.json", '{"changed":true}'
        )
    if gate.startswith("cpu_"):
        path = evidence / "cpu-study-3.11/studies/one/validation.json"
        study = json.loads(path.read_bytes())
        if gate == "cpu_interpreter":
            study["runtime"]["python"] = "3.10.12"
        elif gate == "cpu_source":
            study["controller_source_manifest"]["src/expcon/__init__.py"] = "0" * 64
        elif gate == "cpu_run":
            study["runs"][2]["run_id"] = "unrelated"
        elif gate == "cpu_harness":
            study["validation_harness_sha256"] = "0" * 64
        elif gate == "cpu_protocol":
            study["protocol_sha256"] = "0" * 64
        path.write_text(json.dumps(study))
        # The report can be genuine but still describe a different build or job.
        independent = evidence / "cpu-study-3.11/independent.json"
        recorded = json.loads(independent.read_bytes())
        recorded["study_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        independent.write_text(json.dumps(recorded))
    if gate.startswith("suite_"):
        path = evidence / "validation-3.10/junit.xml"
        old = path.read_text()
        if gate == "suite_interpreter":
            changed = old.replace("3.10.12", "3.11.12")
        elif gate == "suite_commit":
            changed = old.replace(
                'name="source_commit" value="', 'name="source_commit" value="wrong'
            )
        elif gate == "suite_missing_module":
            changed = old.replace(
                'tests.research.test_verification"', 'tests.research.test_fake"'
            )
        elif gate == "suite_truncated":
            changed = old.replace('name="selected" value="', 'name="selected" value="1')
        assert old != changed
        path.write_text(changed)
    if gate in ("install", "demo", "zlib_demo"):
        path = evidence / "package-3.10/package-report.json"
        data = json.loads(path.read_text())
        if gate == "install":
            data["checks"][0]["status"] = "FAIL"
        elif gate == "zlib_demo":
            data["checks"][0]["zlib_demo"]["verdicts"][1] = "SUPPORTED"
        else:
            data["checks"][0]["demo"]["seconds"] = 301
        path.write_text(json.dumps(data))
    if gate == "test":
        write(
            evidence,
            "validation-3.11/junit.xml",
            '<testsuite><testcase name="broken"><failure/></testcase></testsuite>',
        )
    if gate == "pi":
        write(
            evidence,
            "pi-package/sol-pi-integration.json",
            {"host": "Pi 1.5.2", "status": "FAIL"},
        )
    if gate == "replay":
        write(evidence, "validation-3.12/replay.json", {"replay": "FAIL"})
    if gate == "scientific_just_a_claim":
        write(evidence, "scientific-release-v1/results.json", {"status": "PASS"})
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode != 0
    if gate == "scientific_missing":
        assert "scientific release evidence" in failed.stderr
    elif gate == "scientific_just_a_claim":
        assert "replay.py" in failed.stderr
    else:
        # A missing final study must never mask a regression in an earlier gate.
        assert "scientific release evidence" not in failed.stderr
    assert not (release / "SHA256SUMS").exists()
    assert not (release / "validation-summary.json").exists()


def test_manifest_covers_exact_payload_and_refuses_rerun(release_inputs, monkeypatch):
    release, evidence, command, current = release_inputs
    fixture_reports(*release_inputs)
    # These unit fixtures use three dummy binaries. Scope the stand-in to this
    # writer test. Real release assembly runs the independent checker on the wheel.
    monkeypatch.syspath_prepend(str(ROOT / "tools/release"))
    create = runpy.run_path(str(ROOT / "tools/release/manifest.py"))["create"]

    def fixture_gate(folder, wheel, commit):
        assert folder == evidence and wheel == next(release.glob("*.whl"))
        assert (
            commit
            == subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        )
        return {"writer_test": True}

    monkeypatch.setitem(create.__globals__, "scientific_gate", fixture_gate)
    data = create(release, evidence, current["tag"])
    assert data["reports"]["scientific"] == {"writer_test": True}
    assert (
        "PRIVATE-DIAGNOSTICS" not in (release / "validation-summary.json").read_text()
    )
    assert (
        json.loads((release / "validation-summary.json").read_text())["builders"]["uv"]
        == "0.12.5"
    )
    for line in (release / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((release / name).read_bytes()).hexdigest() == digest
    assert (
        json.loads((release / "validation-summary.json").read_text())["tag"]
        == current["tag"]
    )
    assert subprocess.run(command, capture_output=True).returncode != 0
