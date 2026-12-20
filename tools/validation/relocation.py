"""Optional recovery controls for the public study fixtures. Never run the producers."""

from __future__ import annotations

import argparse
import json
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

from expcon.evidence.archive import export_run, verify_archive
from expcon.evidence.collection import locate_evidence
from expcon.hashing.digest import file_sha256
from expcon.service.controller import ExperimentService
from expcon.util.json_io import atomic_json
from expcon.util.path import contained_path, safe_identifier

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / "docs/validation"
CROSSCHECK = runpy.run_path(str(HERE / "routes/records.py"))["crosscheck"]


def require(condition, message):
    if not condition:
        raise ValueError("Recovery check failed: " + message)


def read(path):
    return json.loads(path.read_bytes())


def inventory(source):
    seen = {}
    for p in source.rglob("*"):
        if p.is_symlink():
            require(p.name == ".venv", "unexpected link")
        elif p.is_file():
            seen[p.relative_to(source)] = file_sha256(p)
        elif not p.is_dir():
            raise ValueError("Unexpected file type")
    return seen


def snapshot(source, target):
    require(not target.is_relative_to(source), "output inside its source")
    files = inventory(source)
    shutil.copytree(
        source, target, symlinks=True, ignore=shutil.ignore_patterns(".venv")
    )
    require(files == inventory(target), "copy changed")
    return files


def cpu(source, root):
    checks = {}
    for name, expected in [
        ("clean", None),
        ("changed_dataset", "dataset"),
        ("changed_evidence", "selected evidence"),
    ]:
        workspace = root / name
        files = snapshot(source, workspace)
        study = workspace / "validation.json"
        first = read(study)["runs"][0]
        if name == "changed_dataset":
            path = contained_path(workspace, "data/dataset.json")
        if name == "changed_evidence":
            run_id = safe_identifier(first["run_id"])
            version = safe_identifier(Path(first["evidence_path"]).name)
            path = contained_path(
                workspace,
                f".expcon/runs/{run_id}/evidence_versions/{version}/outputs/model.json",
            )
        if expected:
            # Change a single copied payload, leaving it syntactically valid JSON.
            with path.open("ab") as stream:
                stream.write(b"\n")
        report = root / (name + ".json")
        check = subprocess.run(
            [
                sys.executable,
                "-I",
                "-O",
                "-B",
                HERE / "independent_check.py",
                study,
                report,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if expected:
            require(
                check.returncode != 0
                and not report.exists()
                and check.stderr.rstrip().endswith(
                    "CPU study check failed: " + expected
                ),
                name,
            )
            checks[name] = "REJECTED"
        else:
            require(check.returncode == 0, check.stderr)
            summary = read(report)
            require(
                [r["independent_verdict"] for r in summary["runs"]]
                == ["SUPPORTED"] * 5 + ["NOT_SUPPORTED"],
                "CPU verdicts",
            )
            checks[name] = "PASS"
        require(files == inventory(source), "CPU source changed")
    return {
        **checks,
        "optimization_enabled": True,
        "study_sha256": file_sha256(source / "validation.json"),
    }


def recover(mode, source, root):
    public = PUBLIC / mode
    report = read(public / "report.json")
    require(report["mode"] == mode and len(report["rows"]) == 12, "report")
    require(not (source / ".expcon/archive").exists(), "need an unexported original")
    workspace = root / mode
    before = snapshot(source, workspace)
    service = ExperimentService(workspace)
    exports = []
    for row in report["rows"]:
        run_id = row["run_id"]
        ref = f"experiments/E12_{row['seed']}"
        require(service.inspect(ref)["frozen"], "unfrozen")
        require(
            service.validate(ref)["contract_hash"] == row["contract_hash"], "contract"
        )
        current = service.result(run_id)
        decision = current["adjudication"]
        require(
            current["adjudication_current"]
            and decision["scientific_verdict"] == row["scientific_verdict"]
            and decision["details"]["evidence_id"] == row["evidence_id"]
            and current["bundle_id"] == row["bundle_id"],
            "decision",
        )
        run = service.lifecycle.load_run(run_id)
        outputs = locate_evidence(workspace, run) / "outputs"
        require(outputs.resolve().is_relative_to(workspace), "nonlocal evidence")
        trace = read(public / "traces" / f"{row['seed']}.json")
        records = outputs / "records.zip"
        require(
            file_sha256(outputs / "trace.json") == row["trace_sha256"]
            and read(outputs / "trace.json") == trace
            and file_sha256(records) == row["records_sha256"]
            and CROSSCHECK(records, trace) == row["record_audit"],
            "nested records",
        )
        service.validate(ref)
        first = export_run(workspace, run_id)
        service.validate(ref)
        repeated = export_run(workspace, run_id)
        require(repeated == {**first, "new_payload_bytes": 0}, "repeat export")
        exports.append(first)
    archive = workspace / ".expcon/archive"
    separate = root / (mode + "-archive-only")
    shutil.copytree(archive, separate / ".expcon/archive")
    for item in exports:
        result = verify_archive(separate, item["archive_id"])
        require(
            {**result, "new_payload_bytes": item["new_payload_bytes"]} == item,
            "isolated archive",
        )
    objects = [p for p in (archive / "objects").iterdir() if p.is_file()]
    unique = sum(p.stat().st_size for p in objects)
    require(sum(x["new_payload_bytes"] for x in exports) == unique, "unique bytes")
    require(inventory(source) == before, "original changed")
    require(
        all(file_sha256(workspace / p) == d for p, d in before.items()),
        "copied history changed",
    )
    atomic_json(root / f"{mode}-exports.json", exports, replace=False)
    return {
        "report_sha256": file_sha256(public / "report.json"),
        "runs_recovered": len(exports),
        "nested_audits": len(exports),
        "isolated_manifests_verified": len(exports),
        "files_unchanged_in_each_copy": len(before),
        "logical_bytes": sum(e["logical_bytes"] for e in exports),
        "unique_object_bytes": unique,
        "objects": len(objects),
        "manifest_bytes": sum(e["manifest_bytes"] for e in exports),
        "archive_file_blocks_bytes": sum(
            p.stat().st_blocks * 512 for p in archive.rglob("*") if p.is_file()
        ),
        "repeat_new_payload_bytes": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("legacy", "cpu", "confirmation", "replication", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    for source in (args.legacy, args.cpu, args.confirmation, args.replication):
        require(
            source.is_dir() and not root.is_relative_to(source.resolve()),
            "choose separate paths",
        )
    root.mkdir(parents=True, mode=0o700, exist_ok=False)
    result = {
        "protocol_sha256": file_sha256(PUBLIC / "relocation-amendment.md"),
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
        ).strip(),
        "script_sha256": file_sha256(Path(__file__)),
    }
    legacy = root / "legacy"
    files = snapshot(args.legacy.resolve(), legacy)
    observed = runpy.run_path(str(HERE / "v1_migration.py"))["check"](legacy)
    require(observed == read(PUBLIC / "v1-migration.json"), "v1 compatibility")
    require(
        files == inventory(args.legacy.resolve()) == inventory(legacy),
        "legacy inventory",
    )
    result["v1"] = observed
    result["cpu"] = cpu(args.cpu.resolve(), root)
    atomic_json(root / "transfers.json", result, replace=False)
    print("v1 and CPU checks passed", flush=True)
    for mode in ("confirmation", "replication"):
        result[mode] = recover(mode, getattr(args, mode).resolve(), root)
        print(mode, result[mode]["runs_recovered"], "checked", flush=True)
    atomic_json(
        root / "recovery-report.json", {"status": "PASS", **result}, replace=False
    )


if __name__ == "__main__":
    main()
