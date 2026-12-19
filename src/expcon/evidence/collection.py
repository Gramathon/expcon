"""Normalize local/fetched outputs without flattening stage namespaces."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

from expcon.evidence.evidence import EvidenceError
from expcon.util.path import contained_path, require_regular_tree, safe_identifier


def collect_outputs(lifecycle, run, bundle: Path, raw: Path) -> Path:
    require_regular_tree(raw)
    source = lifecycle.run_dir(run.run_id) / "collections" / uuid.uuid4().hex
    source.mkdir(parents=True)
    contract = json.loads((bundle / "resolved_contract.json").read_text())
    shutil.copy2(bundle / "resolved_contract.json", source / "resolved_contract.json")
    remote_environment = raw / "environment.json"
    environment = (
        json.loads(remote_environment.read_text())
        if run.backend == "kaggle" and remote_environment.is_file()
        else run.metadata.get("environment")
    )
    if not environment:
        raise EvidenceError(
            "Execution environment attestation is missing; fetch host is not execution evidence"
        )
    (source / "environment.json").write_text(
        json.dumps(environment, indent=2, sort_keys=True) + "\n"
    )
    outputs = source / "outputs"
    outputs.mkdir()
    stages = [stage["id"] for stage in contract.get("execution", {}).get("stages", [])]
    for stage in stages:
        stage_root = contained_path(raw, stage)
        if stage_root.is_dir():
            for path in stage_root.rglob("*"):
                if path.is_file():
                    relative = path.relative_to(stage_root).as_posix()
                    checked = contained_path(stage_root, relative)
                    destination = contained_path(source / "stages" / stage, relative)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(checked, destination)
                    if path.name not in {
                        "invocation.json",
                        "process.json",
                        "stdout.log",
                        "stderr.log",
                    }:
                        target = contained_path(outputs / "stages" / stage, relative)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(checked, target)
    for relative in contract["outputs"]["required"]:
        candidates = [contained_path(raw, relative)]
        candidates.extend(contained_path(raw / stage, relative) for stage in stages)
        candidates = [path for path in candidates if path.is_file()]
        if len(candidates) != 1:
            raise EvidenceError(f"Required output missing or ambiguous: {relative}")
        destination = contained_path(outputs, relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(candidates[0], destination)
    metrics_relative = contract.get("evaluation", {}).get(
        "metrics_file", "metrics.json"
    )
    metrics_source = contained_path(outputs, metrics_relative)
    if metrics_source.is_file():
        destination = source / "metrics/metrics.json"
        destination.parent.mkdir()
        shutil.copy2(metrics_source, destination)
    for name in ("results.json", "artifact_custody.json"):
        if (raw / name).is_file():
            shutil.copy2(raw / name, source / name)
    return source


def recorded_evidence(workspace: Path, run_id: str, reference: str) -> Path:
    """Preserve the selected version, never the originating host's directory.

    The released controller recorded absolute paths. A restored copy must not
    silently verify a different, still-mounted workspace or another version.
    """
    root = Path(workspace).resolve()
    identifier = safe_identifier(run_id)
    parts = Path(reference).parts
    prefix = (".expcon", "runs", identifier, "evidence_versions")
    relative: tuple[str, ...]
    if parts[-5:-1] == prefix:
        relative = (*prefix, safe_identifier(parts[-1]))
    else:
        for suffix in (
            (".expcon", "runs", identifier, "evidence"),
            (".expcon", "fetched", identifier, "evidence"),
            (".expcon", "fetched", identifier),
        ):
            if parts[-len(suffix) :] == suffix:
                relative = suffix
                break
        else:
            raise ValueError("INVALID_EVIDENCE_REFERENCE")
    selected = contained_path(root, "/".join(relative))
    if selected.resolve() != selected:
        raise ValueError("INVALID_EVIDENCE_REFERENCE")
    return selected


def locate_evidence(workspace: Path, run) -> Path:
    if run.metadata.get("evidence_path"):
        return recorded_evidence(workspace, run.run_id, run.metadata["evidence_path"])
    for path in (
        workspace / ".expcon/runs" / run.run_id / "evidence",
        workspace / ".expcon/fetched" / run.run_id / "evidence",
    ):
        if path.is_dir():
            return path
    return workspace / ".expcon/fetched" / run.run_id
