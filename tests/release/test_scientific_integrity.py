"""Small development controls. CI also executes the released wheel in a separate job."""

import ast
import hashlib
import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/validation/scientific"
SPEC = TOOLS / "v1"
ORACLE = runpy.run_path(str(TOOLS / "oracle.py"))
PRODUCER = runpy.run_path(str(SPEC / "pack.py"))
COMPARE = runpy.run_path(str(TOOLS / "compare.py"))["compare"]


def test_e15_scientific_protocol_is_versioned_and_pinned():
    catalog = (TOOLS / "v1.sha256").read_text().splitlines()
    expected = sorted(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  v1/{p.name}"
        for p in SPEC.iterdir()
        if p.is_file()
    )
    assert sorted(catalog) == expected
    spec = json.loads((SPEC / "protocol.json").read_bytes())
    assert spec["profiles"]["extended"] == spec["profiles"]["release"]
    assert (
        set(spec["profiles"]["smoke"])
        < set(spec["profiles"]["full"])
        < set(spec["profiles"]["release"])
    )


@pytest.mark.parametrize(
    "units,capacity", [(7, 7), (8, 11), (10, 18), (10, 19), (16, 20), (23, 30)]
)
def test_e15_search_matches_enumeration_on_other_orders(units, capacity):
    domestic = json.loads((SPEC / "development.json").read_bytes())["domestic"]
    order = {**domestic, "units": units, "max_weight": capacity}
    candidate, proxy = PRODUCER["propose"](order, "optimise")
    measured = ORACLE["measure"](order, candidate["boxes"])
    target = ORACLE["objective"](order)
    assert measured["units"] == units and measured["weight"] <= capacity
    assert measured["cost"] == target["optimum_cost"]
    assert proxy["quoted_saving"] == target["baseline_cost"] - measured["cost"]


@pytest.mark.parametrize("program", ["arithmetic", "resources"])
@pytest.mark.parametrize("boxes", [["unlisted"], ["standard"] * 21, [], [True]])
def test_e15_reviewers_independently_reject_malformed_or_wrong_quantities(
    program, boxes
):
    message = {
        "artifacts": {"packing.json": {"boxes": boxes}},
        "fixtures": {
            "development": {
                "cases": json.loads((SPEC / "development.json").read_bytes())
            }
        },
    }
    result = subprocess.check_output(
        [sys.executable, "-I", "-S", "-O", "-B", SPEC / f"{program}.py"],
        input=json.dumps(message).encode(),
        timeout=20,
    )
    observed = json.loads(result)
    assert observed["decision"] == "REJECT" and "observations" not in observed


def test_e15_oracle_has_no_controller_or_workload_imports():
    for name in ("replay", "oracle", "receipts"):
        syntax = ast.parse((TOOLS / f"{name}.py").read_text())
        for node in ast.walk(syntax):
            if isinstance(node, ast.ImportFrom):
                assert node.module in sys.stdlib_module_names | {"oracle", "receipts"}
            if isinstance(node, ast.Import):
                assert all(part.name in sys.stdlib_module_names for part in node.names)
            assert not isinstance(node, ast.Assert), "Release checks must run under -O"


def test_e15_compare_only_like_protocols_and_profiles():
    row = {"observed_verdict": "NOT_SUPPORTED", "run_id": "one"}
    report = {
        "source_commit": "A",
        "protocol": "packing",
        "protocol_sha256": "one",
        "profile": "full",
        "objective": {},
        "campaign": None,
        "arms": {"negative": row},
    }
    other = {
        **report,
        "source_commit": "B",
        "arms": {"negative": {**row, "run_id": "two"}},
    }
    assert COMPARE(report, other)["changes"] == {}
    other["arms"]["negative"]["observed_verdict"] = "SUPPORTED"
    assert COMPARE(report, other)["changes"] == {
        "negative": {"observed_verdict": ["NOT_SUPPORTED", "SUPPORTED"]}
    }
    for field in ("protocol_sha256", "profile"):
        with pytest.raises(ValueError, match="Incomparable"):
            COMPARE(report, {**other, field: "other"})


def test_e15_publication_depends_on_the_same_wheel_and_scientific_replay():
    def workflow(stem):
        return yaml.load(
            (ROOT / ".github/workflows" / f"{stem}.yml").read_bytes(),
            Loader=yaml.BaseLoader,
        )

    publish = workflow("publish-release")["jobs"]
    assert publish["scientific"]["needs"] == "packages"
    assert publish["scientific"]["uses"] == "./.github/workflows/scientific-release.yml"
    assert "scientific" in publish["assemble"]["needs"]
    assert publish["provenance"]["needs"] == "assemble"
    assert "provenance" in publish["publish"]["needs"]
    for name, trigger, profile in [
        ("scientific-smoke", "pull_request", "smoke"),
        ("scientific-extended", "schedule", "extended"),
        ("scientific-release", "workflow_call", "release"),
    ]:
        config = workflow(name)
        assert trigger in config["on"] and config["permissions"] == {"contents": "read"}
        (job,) = config["jobs"].values()
        assert job["uses"] == "./.github/workflows/scientific-integrity.yml"
        assert job["with"]["profile"] == profile
    common = workflow("scientific-integrity")
    assert common["on"]["push"]["branches"] == ["main"]
    assert common["jobs"]["reproduce"]["needs"] == "experiment"
    steps = common["jobs"]["experiment"]["steps"]
    downloads = [
        s["with"]["name"]
        for s in steps
        if "actions/download-artifact@" in s.get("uses", "")
    ]
    assert downloads == ["python-dist"]
    assert all(
        "continue-on-error" not in step
        for job in common["jobs"].values()
        for step in job["steps"]
    )
