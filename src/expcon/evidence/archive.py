"""Copy-only local archival. Existing evidence and objects are never rewritten."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Iterator

from expcon.evidence.collection import locate_evidence
from expcon.evidence.selection import selected_result
from expcon.hashing.digest import file_sha256, sha256_hex
from expcon.lifecycle.experiment_state import ExperimentLifecycle, RunRecord
from expcon.util.json_io import atomic_json, file_lock
from expcon.util.path import contained_path
from expcon.verification.policy import material


def _digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("INVALID_ARCHIVE_DIGEST")
    return value


def _files(root: Path, directory: Path, run: RunRecord) -> Iterator[tuple[str, Path]]:
    evidence = locate_evidence(root, run)
    evidence.resolve().relative_to(directory.resolve())
    for location in (
        directory / "bundle",
        directory / "inputs",
        directory / "journal",
        evidence,
    ):
        if location.is_symlink():
            raise ValueError("ARCHIVE_SYMLINK")
        for path in sorted(location.rglob("*")):
            if path.is_symlink():
                raise ValueError("ARCHIVE_SYMLINK")
            if path.is_file():
                yield path.relative_to(directory).as_posix(), path
    for label in ("verification", "adjudication", "review"):
        if ref := run.metadata.get(f"{label}_path"):
            path = contained_path(root, ref)
            yield path.relative_to(directory).as_posix(), path
    contract = run.metadata["frozen_contract"]
    if contract["schema_version"] == 2:
        material(root, contract)
        policy = contract["evaluation"]["review"]
        for check in policy["verifiers"]:
            name = f"trust/verifiers/{check['id']}/{check['version']}.py"
            yield name, contained_path(root, ".expcon/" + name)
        for fixture in policy.get("fixtures", []):
            name = f"trust/fixtures/{fixture['sha256']}.json"
            yield name, contained_path(root, ".expcon/" + name)
    if campaign := run.metadata.get("campaign"):
        name = f"campaigns/{campaign['id']}"
        for suffix in ("registration.json", f"attempts/{campaign['arm']}.json"):
            yield f"{name}/{suffix}", contained_path(root, f".expcon/{name}/{suffix}")


def _store(source: Path, target: Path, digest: str) -> int:
    target.parent.mkdir(parents=True, exist_ok=True)
    added = 0
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=target.parent) as tmp:
            with source.open("rb") as stream:
                shutil.copyfileobj(stream, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            if file_sha256(Path(tmp.name)) != digest:
                raise ValueError("SOURCE_CHANGED_DURING_EXPORT")
            try:
                os.link(tmp.name, target)
                added = tmp.tell()
            except FileExistsError:
                pass
    if target.is_symlink() or not target.is_file() or file_sha256(target) != digest:
        raise ValueError("ARCHIVE_OBJECT_CHANGED")
    return added


def export_run(root: Path, run_id: str) -> dict:
    lifecycle = ExperimentLifecycle(root)
    directory = lifecycle.run_dir(run_id)
    root = lifecycle.workspace_root
    with file_lock(directory / ".evidence.lock"):
        run = lifecycle.load_run(run_id)
        selection = selected_result(root, run)
        if not selection["adjudication_current"]:
            raise ValueError("CURRENT_ADJUDICATION_REQUIRED")
        inventory = {}
        added = 0
        for name, source in _files(root, directory, run):
            digest = file_sha256(source)
            target = contained_path(root, f".expcon/archive/objects/{digest}")
            added += _store(source, target, digest)
            inventory[name] = {"sha256": digest, "bytes": source.stat().st_size}
        if not selected_result(root, run)["adjudication_current"]:
            raise ValueError("SOURCE_CHANGED_DURING_EXPORT")
        manifest = {
            "algorithm": "expcon-archive-v1",
            "run_id": run_id,
            "revision": run.revision,
            "contract_hash": run.contract_hash,
            "bundle_id": run.bundle_id,
            "evidence_id": selection["adjudication"]["details"]["evidence_id"],
            "files": inventory,
        }
        identity = sha256_hex(manifest)
        path = contained_path(root, f".expcon/archive/manifests/{identity}.json")
        try:
            atomic_json(path, manifest, replace=False)
        except FileExistsError:
            if json.loads(path.read_text()) != manifest:
                raise ValueError("ARCHIVE_MANIFEST_CHANGED") from None
        return {**verify_archive(root, identity), "new_payload_bytes": added}


def verify_archive(root: Path, archive_id: str) -> dict:
    identity = _digest(archive_id)
    path = contained_path(root, f".expcon/archive/manifests/{identity}.json")
    manifest = json.loads(path.read_text())
    if sha256_hex(manifest) != identity or manifest["algorithm"] != "expcon-archive-v1":
        raise ValueError("ARCHIVE_MANIFEST_CHANGED")
    unique = {}
    logical = 0
    for name, entry in manifest["files"].items():
        contained_path(path.parent, name)
        digest = _digest(entry["sha256"])
        blob = contained_path(root, f".expcon/archive/objects/{digest}")
        if digest not in unique:
            if blob.is_symlink() or not blob.is_file() or file_sha256(blob) != digest:
                raise ValueError("ARCHIVE_OBJECT_CHANGED")
            unique[digest] = blob.stat().st_size
        if unique[digest] != entry["bytes"]:
            raise ValueError("ARCHIVE_SIZE_MISMATCH")
        logical += entry["bytes"]
    return {
        "archive_id": identity,
        "run_id": manifest["run_id"],
        "status": "PASS",
        "files": len(manifest["files"]),
        "objects": len(unique),
        "logical_bytes": logical,
        "unique_payload_bytes": sum(unique.values()),
        "manifest_bytes": path.stat().st_size,
    }
