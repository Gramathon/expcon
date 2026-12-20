import json

import pytest

from expcon.demo import execute, finish
from expcon.evidence.archive import export_run, verify_archive
from expcon.evidence.collection import locate_evidence
from expcon.evidence.comparison import compare, resources
from expcon.hashing.digest import file_sha256
from expcon.service import operations


def test_e09_repeat_export_and_corruption(study):
    run_id = study.completed()["run_id"]
    directory = study.service.lifecycle.run_dir(run_id)

    def inventory():
        return {
            p.relative_to(directory): file_sha256(p)
            for p in directory.rglob("*")
            if p.is_file()
        }

    before = inventory()
    stats = export_run(study.root, run_id)
    assert 0 < stats["unique_payload_bytes"] < stats["logical_bytes"]
    assert stats["new_payload_bytes"] == stats["unique_payload_bytes"]
    second = export_run(study.root, run_id)
    assert second["new_payload_bytes"] == 0
    assert second["archive_id"] == stats["archive_id"]
    assert inventory() == before
    archive = study.root / ".expcon/archive"
    blob = next((archive / "objects").iterdir())
    blob.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="OBJECT_CHANGED"):
        verify_archive(study.root, stats["archive_id"])
    with pytest.raises(ValueError, match="OBJECT_CHANGED"):
        export_run(study.root, run_id)
    assert inventory() == before
    assert blob.read_bytes() == b"tampered"


def test_e09_immutable_manifest_and_verified_inputs(study):
    run_id = study.completed()["run_id"]
    stats = export_run(study.root, run_id)
    path = study.root / ".expcon/archive/manifests" / (stats["archive_id"] + ".json")
    manifest = json.loads(path.read_text())
    assert "trust/verifiers/relax/v1.py" in manifest["files"]
    assert any(k.startswith("trust/fixtures/") for k in manifest["files"])
    manifest["files"] = {}
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="MANIFEST_CHANGED"):
        verify_archive(study.root, stats["archive_id"])
    with pytest.raises(ValueError, match="INVALID_ARCHIVE_DIGEST"):
        verify_archive(study.root, "../another")
    run = study.service.lifecycle.load_run(run_id)
    (locate_evidence(study.root, run) / "outputs/route.json").write_text("{}")
    with pytest.raises(ValueError, match="CURRENT_ADJUDICATION_REQUIRED"):
        export_run(study.root, run_id)


def test_e10_equivalence_separate_from_execution_and_performance(study):
    first = study.completed()["run_id"]
    ref = "experiments/best"
    replay = finish(study.service, ref, execute(study.service, ref))["run_id"]
    result = compare(study.root, first, replay, "route.json")
    assert result["byte_equivalent"] and result["distinct_run_ids"]
    assert (
        result["same_bundle"] and result["same_design"] and result["same_environment"]
    )
    observed = resources(study.root, first)
    assert observed["reported_accelerator"]["type"] == "cpu"
    assert observed["physical_execution"] == "UNATTESTED"
    assert (
        observed["performance_improvement"]
        == observed["operational_readiness"]
        == "NOT_EVALUATED"
    )
    assert observed["stages"][0]["elapsed_seconds"] > 0
    assert observed["stages"][0]["controller_children_cpu_seconds"] >= 0
    assert observed["transfer_seconds"] is observed["accelerator_seconds"] is None
    changed = study.completed("other", [0, 5])["run_id"]
    assert not compare(study.root, first, changed, "route.json")["byte_equivalent"]
    with pytest.raises(ValueError, match="REQUIRED_OUTPUT_ONLY"):
        compare(study.root, first, changed, "../run.json")
    run = study.service.lifecycle.load_run(first)
    (locate_evidence(study.root, run) / "environment.json").write_text(
        '{"accelerator":"gpu"}'
    )
    with pytest.raises(ValueError, match="VERIFIED_EVIDENCE_REQUIRED"):
        compare(study.root, first, replay, "route.json")


def test_e10_unattested_device_label_refused(study):
    ref = study.draft()
    result = operations.run(
        study.root, study.root / ref, "local", None, "gpu", (), (), True
    )
    assert result["status"] == "BLOCKED"
    assert not study.service.lifecycle.list_runs()
