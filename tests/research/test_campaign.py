import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from expcon.campaign import Campaign
from expcon.demo import execute, finish
from expcon.evidence.collection import locate_evidence
from expcon.service import operations


def test_e04_new_process_recovery(study):
    plan = study.plan()
    study.register(plan)
    base = study.run("base")
    checkpoint = study.campaign.checkpoint("routes")
    assert checkpoint["arms"]["base"]["outcome"] == "NOT_SUPPORTED"
    assert checkpoint["eligible"] == ["followup"]
    assert study.campaign.checkpoint("routes") == checkpoint
    child = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "from expcon.cli import main; main()",
            "campaign",
            "inspect",
            "routes",
            "--json",
        ],
        cwd=study.root,
        capture_output=True,
        text=True,
        check=True,
        env={},
    )
    assert json.loads(child.stdout) == {
        k: v for k, v in checkpoint.items() if k != "checkpoint_id"
    }
    assert Campaign(study.root).run("routes", "base")["run_id"] == base["run_id"]
    assert len(study.service.lifecycle.list_runs()) == 1
    # A note can express a different opinion. Decisions still come from the run.
    study.service.record(
        "decisions",
        {"interpretation": "SUPPORTED", "referenced_runs": [base["run_id"]]},
    )
    assert study.campaign.checkpoint("routes") == checkpoint


def test_e04_unconfirmed_submission_never_retried(study, monkeypatch):
    study.register(study.plan())

    def interrupted(*args, **kwargs):
        raise RuntimeError("lost controller")

    monkeypatch.setattr(operations, "run", interrupted)
    with pytest.raises(RuntimeError, match="lost controller"):
        study.campaign.run("routes", "base")
    restored = Campaign(study.root)
    assert restored.inspect("routes")["decision"] == "BLOCKED"
    assert restored.run("routes", "base")["outcome"] == "UNKNOWN"
    assert not study.service.lifecycle.list_runs()


def test_e05_duplicate_design_requires_explicit_replication(study):
    plan = study.plan()
    replica = {
        "id": "replica",
        "experiment": study.draft("renamed", [0, 5]),
        "family": "other",
    }
    plan["arms"].append(replica)
    with pytest.raises(ValueError, match="DUPLICATE_DESIGN"):
        study.campaign.prepare(plan)
    replica["replicate_of"] = "base"
    study.register(plan)
    assert study.campaign.inspect("routes")["eligible"] == ["base"]
    study.run("base")
    assert "replica" in study.campaign.inspect("routes")["eligible"]
    study.run("replica")
    matches = study.service.prior("experiments/control")
    assert matches["count"] == 2
    assert all(
        item["relation"] == "SAME_DESIGN" and item["outcome"] == "NOT_SUPPORTED"
        for item in matches["items"]
    )
    assert study.service.prior(family="other")["count"] == 1
    assert (
        study.service.prior("experiments/best")["items"][0]["relation"]
        == "SAME_STATEMENT"
    )


def test_e05_replication_with_changed_science_rejected(study):
    plan = study.plan()
    plan["arms"][0]["replicate_of"] = "base"
    with pytest.raises(ValueError, match="REPLICATION_DESIGN_MISMATCH"):
        study.campaign.prepare(plan)


def test_e08_negative_releases_successor_then_promotion_invalidated_by_tamper(study):
    plan = study.plan()
    study.register(plan)
    with pytest.raises(ValueError, match="ARM_NOT_ELIGIBLE"):
        study.campaign.run("routes", "followup")
    first = study.campaign.run("routes", "base")
    assert study.campaign.inspect("routes")["decision"] == "AWAIT_RESULTS"
    finish(study.service, "experiments/control", first["run_id"])
    result = study.run("followup")
    brief = study.campaign.checkpoint("routes")
    assert brief["decision"] == "PROMOTE"
    assert brief["closing_runs"] == [result["run_id"]]
    run = study.service.lifecycle.load_run(first["run_id"])
    (locate_evidence(study.root, run) / "outputs/metrics.json").write_text("{}")
    recovered = Campaign(study.root).inspect("routes")
    assert recovered["decision"] == "BLOCKED"
    assert not recovered["closing_runs"] and not recovered["eligible"]


@pytest.mark.parametrize(
    ("max_runs", "expected"), [(1, "STOP_BUDGET"), (3, "STOP_EXHAUSTED")]
)
def test_e08_conditional_termination(study, max_runs, expected):
    plan = study.plan()
    plan["max_runs"] = max_runs
    if max_runs > 1:
        plan["arms"][0]["requires"]["base"] = "SUPPORTED"
    study.register(plan)
    study.run("base")
    assert study.campaign.inspect("routes")["decision"] == expected
    with pytest.raises(ValueError, match="ARM_NOT_ELIGIBLE"):
        study.campaign.run("routes", "followup")


def test_e08_parallel_arms_and_concurrent_duplicate_calls(study):
    plan = study.plan()
    arm = plan["arms"][0]
    del arm["requires"], arm["control"]
    study.register(plan)
    assert set(study.campaign.inspect("routes")["eligible"]) == {"base", "followup"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(
            pool.map(lambda _: Campaign(study.root).run("routes", "base"), range(2))
        )
    assert records[0]["run_id"] == records[1]["run_id"]
    assert {row["status"] for row in records} == {"EXISTING", "COMPLETED"}
    assert study.campaign.inspect("routes")["attempts"] == 1
    assert study.campaign.inspect("routes")["eligible"] == ["followup"]


def test_e08_campaign_only_uses_reserved_runs(study):
    plan = study.plan()
    study.register(plan)
    ref = "experiments/best"
    run_id = execute(study.service, ref)
    assert finish(study.service, ref, run_id)["scientific_verdict"] == "SUPPORTED"
    assert study.campaign.inspect("routes")["attempts"] == 0
    assert study.campaign.inspect("routes")["decision"] == "CONTINUE"


@pytest.mark.parametrize(
    "problem",
    [
        "cycle",
        "unknown",
        "invalid_budget",
        "unknown_objective",
        "duplicate",
        "unexpected",
    ],
)
def test_e08_plan_validation(study, problem):
    plan = study.plan()
    if problem == "cycle":
        plan["arms"][1]["requires"] = {"followup": "SUPPORTED"}
    if problem == "unknown":
        plan["arms"][1]["control"] = "missing"
    if problem == "invalid_budget":
        plan["max_runs"] = True
    if problem == "unknown_objective":
        plan["objective"] = ["missing"]
    if problem == "duplicate":
        plan["arms"].append(plan["arms"][1])
    if problem == "unexpected":
        plan["promote"] = True
    with pytest.raises(ValueError):
        study.campaign.prepare(plan)


def test_e08_plan_replacement_and_changed_identity(study):
    plan = study.plan()
    original = study.register(plan)
    plan["max_runs"] = 1
    with pytest.raises(ValueError, match="CANDIDATE_CHANGED"):
        study.campaign.register(plan, original["plan_id"])
    with pytest.raises(ValueError, match="ALREADY_REGISTERED"):
        study.register(plan)
    path = study.campaign.directory("routes") / "registration.json"
    frozen = json.loads(path.read_text())
    frozen["plan"]["max_runs"] = 100
    path.write_text(json.dumps(frozen))
    with pytest.raises(ValueError, match="REGISTRATION_CHANGED"):
        study.campaign.inspect("routes")


def test_e08_quarantine_branch_is_explicit(study):
    plan = study.plan()
    plan["arms"][1]["experiment"] = study.draft("illegal", [0, 1, 5])
    del plan["arms"][0]["control"]
    plan["arms"][0]["requires"]["base"] = "QUARANTINED"
    study.register(plan)
    result = study.run("base")
    assert result["scientific_verdict"] == "INCONCLUSIVE"
    assert study.campaign.inspect("routes")["eligible"] == ["followup"]
