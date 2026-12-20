"""Fail closed on missing, mismatched or failed release evidence. Emit allowlisted facts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from version import ROOT, check

PYTHONS = ("3.10", "3.11", "3.12")
DEMO = [["QUARANTINED", "INCONCLUSIVE"], ["AGREED", "SUPPORTED"]]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, name):
    if not condition:
        raise ValueError("Missing or failed release gate: " + name)


def report(root, name):
    path = root / name
    path.resolve().relative_to(root.resolve())
    require(
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_size <= 16 * 1024**2,
        name,
    )
    return path


def document(root, name):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), name)
        return dict(pairs)

    data = json.loads(report(root, name).read_bytes(), object_pairs_hook=unique)
    json.dumps(data, allow_nan=False)
    require(isinstance(data, dict), name)
    return data


def test_gate(evidence, label, revision, runtime):
    name = f"validation-{label}/junit.xml"
    junit = report(evidence, name)
    (suite,) = ET.parse(junit).iter("testsuite")
    cases = suite.findall("testcase")
    props = suite.findall("properties/property")
    values = {p.get("name"): p.get("value") for p in props}
    require(
        len(values) == len(props)
        and values.get("source_commit") == revision
        and values.get("python") == runtime
        and values.get("selected") == suite.get("tests") == str(len(cases))
        and suite.get("errors") == suite.get("failures") == "0",
        name,
    )
    classes = {case.get("classname", "") for case in cases}
    for file in (ROOT / "tests").rglob("test_*.py"):
        module = ".".join(file.relative_to(ROOT).with_suffix("").parts)
        require(any(c == module or c.startswith(module + ".") for c in classes), module)
    skipped = []
    passed = set()
    for case in cases:
        test = case.get("name", "")
        require(case.find("failure") is None and case.find("error") is None, name)
        if case.find("skipped") is not None:
            require(
                test
                in {"test_live_kaggle_opt_in[False]", "test_live_kaggle_opt_in[True]"},
                name,
            )
            skipped.append(test)
        elif hit := re.match(r"test_e(\d{2})_", test):
            passed.add(int(hit[1]))
    require(
        set(range(1, 14)) <= passed and suite.get("skipped") == str(len(skipped)),
        name,
    )
    coverage = document(evidence, f"validation-{label}/coverage.json")["totals"]
    require(
        0 < coverage["percent_covered"] <= 100 and coverage["num_branches"] > 0, name
    )
    return {
        "runtime": runtime,
        "passed": len(cases) - len(skipped),
        "skipped": len(skipped),
        "junit_sha256": digest(junit),
        "coverage_sha256": digest(evidence / f"validation-{label}/coverage.json"),
        "coverage_percent": float(coverage["percent_covered"]),
    }


def cpu_gate(evidence, label, runtime):
    name = f"cpu-study-{label}/independent.json"
    data = document(evidence, name)
    require(data["status"] == "PASS", name)
    sources = list((evidence / f"cpu-study-{label}/studies").glob("*/validation.json"))
    require(
        len(sources) == 1
        and digest(report(evidence, str(sources[0].relative_to(evidence))))
        == data["study_sha256"],
        name,
    )
    rows = data["runs"]
    require(len(rows) == 6 and len({r["run_id"] for r in rows}) == 6, name)
    study = document(evidence, str(sources[0].relative_to(evidence)))
    # A correctly hashed, independently scored report can still be for another build.
    require(
        study["status"] == "PASSED"
        and study["runtime"]["python"].split()[0] == runtime
        and study["controller_source_manifest"]
        == {
            str(path.relative_to(ROOT)): digest(path)
            for path in (ROOT / "src/expcon").rglob("*.py")
        }
        and study["validation_harness_sha256"]
        == digest(ROOT / "tools/validation/run_study.py")
        and study["protocol_sha256"]
        == digest(ROOT / "tools/validation/workload/protocol.json")
        and [r["run_id"] for r in study["runs"]] == [r["run_id"] for r in rows],
        name,
    )
    verdicts = [r["independent_verdict"] for r in rows]
    require(verdicts == ["SUPPORTED"] * 5 + ["NOT_SUPPORTED"], name)
    require(
        all(
            r["anchored"] is True
            and r["evidence_files_checked"] > 0
            and r["payload_files_checked"] > 0
            for r in rows
        ),
        name,
    )
    return {
        "status": "PASS",
        "runtime": runtime,
        "anchored_runs": 6,
        "supported": 5,
        "not_supported": 1,
        "study_sha256": data["study_sha256"],
        "report_sha256": digest(evidence / name),
    }


def package_gate(evidence, label, version, wheel, sdist):
    name = f"package-{label}/package-report.json"
    data = document(evidence, name)
    require(data["wheel_sha256"] == wheel and data["sdist_sha256"] == sdist, name)
    require(len(data["checks"]) == 1, name)
    row = data["checks"][0]
    runtime = row["runtime"]
    require(
        row["python"] == label
        and re.fullmatch(re.escape(label) + r"\.\d+", runtime["python"]),
        name,
    )
    require(row["status"] == "PASS" and row["sdist_installed"] is True, name)
    require(runtime["version"] == row["skill_version"] == version["python"], name)
    require(row["events"] and all(e["returncode"] == 0 for e in row["events"]), name)
    mcp = row["mcp"]
    require(
        mcp
        == {
            "transport": "stdio",
            "status": "PASS",
            "tool_schema": "expcon-tools-v2",
            "tools": 34,
            "version": version["python"],
        },
        name,
    )
    zlib_demo = row.get("zlib_demo", {})
    require(
        zlib_demo.get("protocol") == "rattle-zlib-v1"
        and zlib_demo.get("mode") == "recorded"
        and zlib_demo.get("independent_replay") == "PASS"
        and zlib_demo.get("verdicts") == ["INCONCLUSIVE", "NOT_SUPPORTED", "SUPPORTED"]
        and type(zlib_demo["seconds"]) in (float, int)
        and 0 < zlib_demo["seconds"] <= 300,
        name,
    )
    demo = row["demo"]
    require(demo["independent_replay"] == "PASS", name)
    require(
        row["runtime_controls"] == {"timeout": "TIMED_OUT", "manual": "CANCELLED"}, name
    )
    require(
        demo["decisions"] == DEMO
        and math.isfinite(demo["seconds"])
        and 0 < demo["seconds"] <= 300,
        name,
    )
    return {
        "status": "PASS",
        "runtime": runtime["python"],
        "core_and_mcp": True,
        "sdist_installed": True,
        "demo_seconds": float(demo["seconds"]),
        "demo_replay": "PASS",
        "zlib_recorded_replay": "PASS",
        "zlib_demo_seconds": float(zlib_demo["seconds"]),
        "runtime_controls": row["runtime_controls"],
        "skill_version": version["python"],
        "tool_schema": mcp["tool_schema"],
        "report_sha256": digest(evidence / name),
    }


def pi_gate(evidence, sol, wheel, pi):
    name = "pi-package/" + ("sol-" if sol else "") + "pi-integration.json"
    data = document(evidence, name)
    require(data["host"] == "Pi 1.5.2" and data["status"] == "PASS", name)
    require(
        data["toolSchema"] == "expcon-tools-v2" and bool(data["solPi"]) == sol, name
    )
    require(data["wheelSha256"] == wheel and data["piSha256"] == pi, name)
    require(
        data["corruption"] == "INVALID / INCONCLUSIVE"
        and data["recovery"] == "same idempotency keys retained run IDs",
        name,
    )
    require(
        [r["verdict"] for r in data["results"]] == ["SUPPORTED", "NOT_SUPPORTED"], name
    )
    require(all(r["execution"] == "COMPLETED" for r in data["results"]), name)
    return {
        "status": "PASS",
        "host": data["host"],
        "sol_pi": sol,
        "reconnect": True,
        "tamper_rejected": True,
        "report_sha256": digest(evidence / name),
    }


def scientific_gate(evidence, wheel, commit):
    """Reproduce the release study here, after downloading it and before sealing anything."""
    source = evidence / "scientific-release-v1"
    require(source.is_dir() and not source.is_symlink(), "scientific release evidence")
    output = subprocess.check_output(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            ROOT / "tools/validation/scientific/replay.py",
            source,
            "--profile",
            "release",
            "--commit",
            commit,
            "--wheel",
            wheel,
        ],
        timeout=120,
    )
    measured = json.loads(output)
    require(
        measured["status"] == "PASS"
        and measured["profile"] == "release"
        and measured["source_commit"] == commit
        and measured["wheel_sha256"] == digest(wheel)
        and measured["manifest_sha256"] == digest(source / "provenance_manifest.json"),
        "scientific release binding",
    )
    # This is the replay's regenerated, portable summary. Raw host paths stay in CI.
    return measured


def create(directory, evidence, tag):
    version = check(tag=tag)
    wheel = f"expcon-{version['python']}-py3-none-any.whl"
    sdist = f"expcon-{version['python']}.tar.gz"
    pi = f"pi-expcon-{version['pi']}.tgz"
    expected = {wheel, sdist, pi}
    actual = {p.name for p in directory.iterdir()}
    require(actual == expected, "Unexpected release assets")
    for name in expected:
        require(report(directory, name).stat().st_size > 0, name)
    assets = {name: digest(directory / name) for name in sorted(expected)}
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    build = document(evidence, "python-dist/build-report.json")
    python_assets = {wheel: assets[wheel], sdist: assets[sdist]}
    require(
        build["status"] == "PASS"
        and build["source_commit"] == sha
        and build["builds"] == [python_assets, python_assets],
        "repeat build",
    )
    pi_build = document(evidence, "pi-package/build-report.json")
    require(
        pi_build["status"] == "PASS"
        and pi_build["source_commit"] == sha
        and pi_build["builds"] == [assets[pi], assets[pi]],
        "Pi repeat build",
    )
    # Publish only version numbers. Raw build logs may include absolute paths.
    uv = re.match(r"uv (\d+\.\d+\.\d+)(?:\s|$)", build["uv"])
    require(
        uv is not None
        and re.fullmatch(r"3\.12\.\d+", build["python"])
        and re.fullmatch(r"v\d+\.\d+\.\d+", pi_build["node"])
        and re.fullmatch(r"\d+\.\d+\.\d+", pi_build["npm"])
        and build["source_date_epoch"] == 1767225600,
        "builder versions",
    )
    builders = {
        "python": build["python"],
        "uv": uv[1],
        "source_date_epoch": build["source_date_epoch"],
        "node": pi_build["node"],
        "npm": pi_build["npm"],
    }
    reports = {}
    for label in PYTHONS:
        package = package_gate(evidence, label, version, assets[wheel], assets[sdist])
        reports["package-" + label] = package
        reports["tests-" + label] = test_gate(evidence, label, sha, package["runtime"])
        reports["cpu-" + label] = cpu_gate(evidence, label, package["runtime"])
    for sol in (False, True):
        reports["sol-pi" if sol else "pi"] = pi_gate(
            evidence, sol, assets[wheel], assets[pi]
        )
    replay = document(evidence, "validation-3.12/replay.json")
    protocol = json.loads(
        (
            Path(__file__).resolve().parents[2] / "docs/validation/protocol-v1.json"
        ).read_text()
    )
    seeds = len(protocol["confirmation_seeds"])
    require(
        replay
        == {
            "mode": "confirmation",
            "replay": "PASS",
            "scope": "public transcripts and scoring",
            "seeds": seeds,
            "supported": seeds,
            "not_supported": 0,
        },
        "registered benchmark",
    )
    reports["transcript_replay"] = replay
    reports["scientific"] = scientific_gate(evidence, directory / wheel, sha)
    summary = {
        "status": "PASS",
        "commit": sha,
        "tag": tag,
        "versions": version,
        "workflow": os.environ.get(
            "GITHUB_WORKFLOW_REF", "local-unpublished-validation"
        ),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "reports": reports,
        "artifacts": assets,
        "builders": builders,
        "repeat_builds": {
            "python": 2,
            "pi": 2,
            "python_report_sha256": digest(evidence / "python-dist/build-report.json"),
            "pi_report_sha256": digest(evidence / "pi-package/build-report.json"),
        },
    }
    with (directory / "validation-summary.json").open("x") as out:
        json.dump(summary, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
    notes = (
        f"# EXPCON {tag}\n\n"
        f"Built from `{sha}`. Python `{version['python']}` and Pi `{version['pi']}`.\n\n"
        "This candidate adds opt-in independent review, campaign recovery, local time limits, manual stop and demos for routes and recorded Rattle zlib streams. "
        "Use the verified wheel asset in a fresh virtual environment. The PyPI name belongs to a different project.\n\n"
        "See `validation-summary.json` for the local CPU, packaging, installed MCP, Pi, "
        "tamper, replay and repeat-build gates. The scientific entry contains measured packing controls, "
        "the independently enumerated optimum, campaign outcome and evidence digests. Remote execution and physical accelerators remain unverified. "
        "Use only trusted code on the local host.\n\n"
        f"[Release notes](https://github.com/Gramathon/expcon/blob/{sha}/RELEASE_NOTES.md) · "
        f"[Migration guide](https://github.com/Gramathon/expcon/blob/{sha}/MIGRATION_GUIDE.md)\n"
    )
    with (directory / "release-notes.md").open("x") as out:
        out.write(notes)
    payload = sorted(directory.iterdir())
    with (directory / "SHA256SUMS").open("x") as out:
        out.writelines(f"{digest(p)}  {p.name}\n" for p in payload)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    create(args.directory, args.evidence, args.tag)
