"""E01/E02/E04. Moved synthetic histories must never resolve back to a live source."""

import json
import shutil
from pathlib import Path

import click
import pytest

from expcon.evidence.archive import export_run
from expcon.evidence.collection import locate_evidence
from expcon.service.controller import ExperimentService


def copy_study(study):
    result = study.completed()
    run_id = result["run_id"]
    run = study.service.lifecycle.load_run(run_id)
    recorded = Path(run.metadata["evidence_path"])
    copy = study.root.parent / "restored"
    shutil.copytree(study.root, copy, symlinks=True)
    local = copy / recorded.relative_to(study.root)
    return ExperimentService(copy), run_id, local


def test_e02_tamper_in_copy_cannot_borrow_original_evidence(study):
    restored, run_id, local = copy_study(study)
    # Only this new disposable copy is the negative control.
    (local / "outputs/route.json").write_text("{}")
    selection = restored.result(run_id)
    assert not selection["adjudication_current"]
    assert "EVIDENCE_INVALID" in selection["selection_issues"]
    assert selection["adjudication"] is None
    assert study.service.result(run_id)["adjudication_current"]
    assert restored.prior()["items"][0]["outcome"] == "INVALID"


def test_e04_relocated_history_selects_the_same_version_without_source(study):
    restored, run_id, local = copy_study(study)
    study.root.rename(study.root.with_name("original_offline"))
    run = restored.lifecycle.load_run(run_id)
    assert locate_evidence(restored.root, run) == local
    assert Path(restored.fetch(run_id)["evidence_path"]) == local
    assert restored.result(run_id)["adjudication_current"]
    (route,) = [
        obj
        for obj in restored.artifacts(run_id)["items"]
        if obj["metadata"].get("evidence_path") == "route.json"
    ]
    assert Path(route["path"]) == local / "outputs/route.json"
    answer = restored.artifact_read(run_id, route["artifact_id"])
    assert json.loads(answer["text"]) == json.loads(
        (local / "outputs/route.json").read_bytes()
    )
    assert export_run(restored.root, run_id)["status"] == "PASS"


def test_e02_incomplete_copy_cannot_fall_back_to_a_different_version(study):
    restored, run_id, local = copy_study(study)
    local.rename(local.with_name("other"))
    assert not restored.result(run_id)["adjudication_current"]
    with pytest.raises(click.ClickException, match="Selected evidence is missing"):
        restored.fetch(run_id)
    with pytest.raises(ValueError, match="CURRENT_ADJUDICATION_REQUIRED"):
        export_run(restored.root, run_id)


def test_e02_restored_selection_cannot_link_to_original(study):
    restored, run_id, local = copy_study(study)
    original = study.root / local.relative_to(restored.root)
    local.rename(local.with_name("elsewhere"))
    local.symlink_to(original, target_is_directory=True)
    verdict = restored.result(run_id)
    assert not verdict["adjudication_current"]
    assert "EVIDENCE_INVALID" in verdict["selection_issues"]


def test_e04_legacy_references_preserve_recorded_layout(tmp_path):
    from expcon.evidence.collection import recorded_evidence

    for suffix in (
        ".expcon/runs/run-one/evidence",
        ".expcon/fetched/run-one",
        ".expcon/fetched/run-one/evidence",
        ".expcon/runs/run-one/evidence_versions/selected",
    ):
        for location in (suffix, "/previous/location/" + suffix):
            assert recorded_evidence(tmp_path, "run-one", location) == tmp_path / suffix
    with pytest.raises(ValueError, match="INVALID_EVIDENCE_REFERENCE"):
        recorded_evidence(tmp_path, "run-two", suffix)
