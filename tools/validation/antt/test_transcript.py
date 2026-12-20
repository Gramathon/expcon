"""Post-study controls on disposable copies of the two public receipts. No Rust needed."""

import json
import runpy
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
AUDITOR = runpy.run_path(str(HERE / "check_report.py"))
RECEIPTS = HERE.parents[2] / "docs/validation"


def read(name):
    return json.loads(
        (RECEIPTS / f"antt-{name}.json").read_bytes(),
        object_pairs_hook=AUDITOR["unique"],
    )


def test_reproduction_used_the_registered_inputs_and_distinct_runs():
    original = read("report")
    replay = read("reproduction")
    for doc in (original, replay):
        assert AUDITOR["audit"](doc)["transcript"] == "PASS"
        assert (
            doc["controller_source_commit"]
            == "0dec948832a755d51c7102d8ea81c4a354372ab3"
        )
        assert doc["tools"] == {
            "antt": "b43a87a84ec8b0b4704825e646b508ff7af263497740785d4a720b0bed2740c2",
            "antt-core": "79af9d76f1ab3a07a22ecf7cfd0e8ce0836cd756deed3fcc7c315b2ac3f450ce",
        }
    assert original["frozen"] == replay["frozen"]
    for case, row in original["cases"].items():
        other = replay["cases"][case]
        assert row["run_id"] != other["run_id"]
        assert row["evidence_id"] != other["evidence_id"]
        for key in (
            "bundle_id",
            "inputs_sha256",
            "artifact_sha256",
            "scientific_verdict",
        ):
            assert row[key] == other[key]
        if "core" in row["direct"]:
            assert row["direct"]["core"] == other["direct"]["core"]


@pytest.mark.parametrize(
    "path,change,reason",
    [
        (
            "P.direct.core.stdout",
            lambda s: s.replace("routes.eight", "routes.two"),
            "printed statement P",
        ),
        (
            "P.direct.core.stdout",
            lambda s: s.replace("kernel: proved", ""),
            "kernel qualifications",
        ),
        (
            "P.direct.core.stdout",
            lambda s: s.replace("axioms: none", "axioms: unknown"),
            "kernel qualifications",
        ),
        ("N.direct.check.stdout", lambda s: "Cannot open file", "boundary diagnostic"),
        (
            "H.direct.check.stderr",
            lambda s: "Cannot open file",
            "unfinished proof diagnostic",
        ),
        (
            "S.direct.core.stdout",
            lambda s: s.replace('("routes.next" "routes.eight")', '"routes.eight"'),
            "printed statement S",
        ),
        ("S.scientific_verdict", lambda s: "SUPPORTED", "admission S"),
        ("S.proof_sha256", lambda s: "f" * 64, "artifact S"),
    ],
)
def test_changed_receipt(path, change, reason):
    receipt = read("report")
    target = receipt["cases"]
    *keys, field = path.split(".")
    for key in keys:
        target = target[key]
    target[field] = change(target[field])
    with pytest.raises(ValueError, match=reason):
        AUDITOR["audit"](receipt)


def test_duplicate_fields_are_refused():
    with pytest.raises(ValueError, match="duplicate JSON fields"):
        json.loads('{"answer":1, "answer":2}', object_pairs_hook=AUDITOR["unique"])
