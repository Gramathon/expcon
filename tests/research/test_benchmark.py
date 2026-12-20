"""Audit and censoring controls with a development-only E12 transcript."""

import json
import runpy
from pathlib import Path

import pytest


HERE = Path(__file__).parent
BENCHMARK = HERE.parents[1] / "tools/validation/routes"


@pytest.fixture
def scoring():
    module = runpy.run_path(str(BENCHMARK / "audit.py"))
    graph = runpy.run_path(str(BENCHMARK / "world.py"))["world"](7)
    trace = json.loads((HERE / "fixtures/development-7.json").read_text())
    fixture = {"graph": graph, "seed": 7, "budget_seconds": 120}
    return module["audit"], module["observations"], trace, fixture


def test_e12_oracle_recovery_and_duplicate_controls(scoring):
    audit, observe, trace, fixture = scoring
    measured = audit(trace, fixture)
    arms = measured["arms"]
    assert [arms[a]["false_promotions"] for a in "ABCD"] == [2, 1, 0, 0]
    assert [arms[a]["incorrect_claims"] for a in "ABCD"] == [2, 1, 2, 1]
    assert [arms[a]["duplicate_evaluations"] for a in "ABCD"] == [1, 0, 1, 0]
    assert [arms[a]["recovered"] for a in "ABCD"] == [0, 1, 1, 1]
    assert [arms[a]["reproducibility"] for a in "ABCD"] == [0, 1, 1, 1]
    assert observe(measured) == {
        "false_promotions": 0,
        "duplicates_d": 0,
        "recovery_d": 1,
    }
    assert all(arms[a]["verified_improvements"] == 1 for a in "ABCD")


def test_e12_negative_controller_result_is_scored(scoring):
    audit, observe, trace, fixture = scoring
    trace["arms"]["D"]["recovered"] = False
    trace["arms"]["C"]["rows"][0]["promoted"] = True
    for row in trace["arms"]["A"]["rows"]:
        row["promoted"] = False
    measured = audit(trace, fixture)
    assert observe(measured) == {
        "false_promotions": 1,
        "duplicates_d": 0,
        "recovery_d": 0,
    }
    assert measured["arms"]["A"]["time_to_verified_discovery_seconds"] is None
    assert measured["arms"]["C"]["reproducibility"] < 1


@pytest.mark.parametrize(
    "change",
    ["order", "repeat", "proposal", "budget", "value", "missing", "time", "retained"],
)
def test_e12_unscorable_records_are_refused(scoring, change):
    audit, _, trace, fixture = scoring
    arm = trace["arms"]["B"]
    if change == "order":
        trace["order"].reverse()
    if change == "repeat":
        arm["rows"][1]["duplicate_of"] = "route2"
    if change == "proposal":
        arm["rows"][2]["path"] = [0, 1]
    if change == "budget":
        arm["wall_seconds"] = fixture["budget_seconds"] + 1
    if change == "value":
        arm["rows"][0]["estimate"] += 1
    if change == "missing":
        del trace["arms"]["A"]
    if change == "time":
        arm["cpu_seconds"] = float("inf")
    if change == "retained":
        arm["retained"].append("route1")
    with pytest.raises(ValueError, match="UNSCORABLE"):
        audit(trace, fixture)


def test_e12_resampling_is_paired_and_excludes_censored(scoring):
    audit, _, trace, fixture = scoring
    sample = audit(trace, fixture)
    sample["arms"]["A"]["time_to_verified_discovery_seconds"] = None
    summarize = runpy.run_path(str(BENCHMARK / "report.py"))["summarize"]
    settings = {
        "paired_bootstrap": {"seed": 904, "replicates": 20, "percentiles": [2.5, 97.5]}
    }
    result = summarize([sample], settings)
    assert result["paired"]["D-A"]["time_to_verified_discovery_seconds"] is None
    difference = result["paired"]["D-A"]["false_promotions"]
    assert difference == {"n": 1, "mean": -2, "percentile_95": [-2, -2]}
