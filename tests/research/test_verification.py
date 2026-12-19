import json
import runpy
from pathlib import Path

import pytest
from click.testing import CliRunner

from expcon.adjudication.adjudication import Adjudicator
from expcon.cli import main
from expcon.contract.canonical import compute_scientific_hash
from expcon.contract.contract import ContractError, ExperimentContract
from expcon.demo import GRAPH, execute
from expcon.evidence.collection import locate_evidence
from expcon.service import operations
from expcon.verification.engine import review
from expcon.verification.policy import material, provision


def test_e01_published_identity_vectors(tmp_path):
    migration = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "tools/validation/v1_migration.py")
    )
    root = tmp_path / "legacy"
    result = migration["create"](root)
    assert result["identity"] == {
        "contract_hash": "104c2cdbfbd9b34615f54346532d4029e11b00a3c8547dd9200da12082364691",
        "scientific_hash": "dfb20595c4786bf62745476497d6e79f9643891bc2b310f77a32d7c0aef5e22d",
        "execution_hash": "817401704837fa32cdc7a60e12bad3089b799e3d1adcd50db2378f83b16f4eb3",
        "bundle_id": "0aa336c41a3f376e3a95e62dbcf83f24c98cc8c43e729903ed5c6ca6d054925a",
    }
    assert migration["check"](root)["status"] == "PASS"


def test_e01_review_cannot_be_silently_downgraded(study):
    data = study.contract()
    before = compute_scientific_hash(data)
    data["evaluation"]["review"]["verifiers"][0]["sha256"] = "0" * 64
    assert compute_scientific_hash(data) != before
    data["schema_version"] = 1
    with pytest.raises(ContractError, match="schema_version 2"):
        ExperimentContract(data)


def test_e02_existing_draft_and_lock_protected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["init", "--name", "existing", "--title", "Unchanged"]
    runner = CliRunner()
    assert runner.invoke(main, args).exit_code == 0
    path = tmp_path / "experiments/existing_v001/EXPERIMENT.yaml"
    original = path.read_bytes()
    assert runner.invoke(main, args[:-1] + ["New title"]).exit_code
    assert path.read_bytes() == original
    (path.parent / "contract.lock.json").write_text("{}")
    assert runner.invoke(main, args).exit_code


def test_e02_preverification_and_repeated_fetch(study):
    ref = study.draft()
    run_id = execute(study.service, ref)
    first = study.service.fetch(run_id)
    assert study.service.adjudicate(run_id)["scientific_verdict"] == "INCONCLUSIVE"
    with pytest.raises(ValueError, match="VERIFIED_EVIDENCE_REQUIRED"):
        Adjudicator(study.root).independent_review(run_id)
    assert study.service.verify(run_id)["verified"]
    assert study.service.adjudicate(run_id)["scientific_verdict"] == "SUPPORTED"
    assert operations.fetch(study.root, run_id, None, True) == first
    assert len(study.service.lifecycle.load_run(run_id).metadata["evidence_seals"]) == 1


@pytest.mark.parametrize(
    "target", ["evidence", "review_path", "adjudication_path", "verification_path"]
)
def test_e02_stale_decision_withheld_even_without_explicit_reverify(study, target):
    run_id = study.completed()["run_id"]
    service = study.service
    assert service.result(run_id)["adjudication_current"]
    run = service.lifecycle.load_run(run_id)
    if target == "evidence":
        path = locate_evidence(study.root, run) / "outputs/route.json"
    else:
        path = study.root / run.metadata[target]
    path.write_text('{"scientific_verdict":"SUPPORTED","verified":true}')
    result = service.result(run_id)
    assert result["adjudication"] is None
    assert not result["adjudication_current"]
    assert result["selection_issues"]
    if target == "evidence":
        assert not service.verify(run_id)["verified"]
        assert service.adjudicate(run_id)["scientific_verdict"] == "INCONCLUSIVE"


def test_e03_two_distinct_implementations_agree(study):
    result = study.completed()
    assert result["scientific_verdict"] == "SUPPORTED"
    assert result["independent_verification"] == "AGREED"
    assert result["review"]["observations"] == {"saving": 8, "optimal": 1}
    assert len({check["sha256"] for check in result["review"]["checks"]}) == 2
    assert result["reproducibility"] == "NOT_EVALUATED"


def _alternative(study, body):
    path = study.root / "fixture-checker.py"
    path.write_text(body)
    return provision(study.root, path, verifier_id="alternative", version="v1")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("print('invalid')", "REVIEW_INPUT_OR_RESPONSE_INVALID"),
        ("raise RuntimeError()", "CHECKER_FAILED"),
        ("import time; time.sleep(5)", "CHECKER_TIMEOUT"),
        ("print('a'*66000)", "CHECKER_RESPONSE_TOO_LARGE"),
        (
            """print('{"protocol":"wrong","decision":"ACCEPT"}')""",
            "INVALID_CHECKER_PROTOCOL",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":[8]}')""",
            "INVALID_OBSERVATIONS",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"REJECT","reason":"bad reason"}')""",
            "INVALID_REJECTION",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"SUPPORTED"}')""",
            "INVALID_DECISION",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":{"saving":2,"optimal":1}}')""",
            "VERIFIER_DISAGREEMENT",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":{"saving":true}}')""",
            "INVALID_OBSERVATIONS",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":{"optimal":1}}')""",
            "EXPECTED_TERMINAL_AND_GATES",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":{"saving":1,"saving":8,"optimal":1}}')""",
            "AMBIGUOUS_JSON_KEY",
        ),
        (
            """print('{"protocol":"expcon-review-v1","decision":"REJECT","reason":"INVALID_PATH"}')""",
            "VERIFIER_DISAGREEMENT",
        ),
    ],
)
def test_e03_fail_closed_responses(study, body, reason):
    study.policy["verifiers"][1] = {**_alternative(study, body), "timeout_seconds": 1}
    result = study.completed()
    assert result["evidence_status"] == "VERIFIED"
    assert result["scientific_verdict"] == "INCONCLUSIVE"
    assert result["independent_verification"] == "QUARANTINED"
    assert any(reason in r for r in result["review"]["reasons"])
    assert (
        study.service.adjudicate(result["run_id"])["details"]["review"]
        == result["review"]
    )


def test_e03_dependencies_and_separate_boundary(study, monkeypatch):
    monkeypatch.setenv("EXPCON_TEST_INHERITED", "do-not-inherit")
    dep = _alternative(
        study,
        """import os,sys
if os.getenv("EXPCON_TEST_INHERITED") or not sys.flags.isolated or not sys.flags.no_site:
    raise ValueError()
print('{"protocol":"expcon-review-v1","decision":"REJECT","reason":"CONTROL"}')
""",
    )
    study.policy["verifiers"][0]["requires"] = ["alternative"]
    study.policy["verifiers"][1] = dep
    checks = study.completed()["review"]["checks"]
    assert [(r["id"], r["decision"]) for r in checks] == [
        ("alternative", "REJECT"),
        ("enumerate_paths", "SKIPPED"),
    ]


@pytest.mark.parametrize(
    "problem",
    ["self", "unknown", "duplicate", "duplicate_bytes", "unregistered", "proof"],
)
def test_e03_invalid_dependencies_and_unchecked_claims(study, problem):
    policy = study.policy
    checks = policy["verifiers"]
    if problem == "self":
        checks[0]["requires"] = [checks[0]["id"]]
    if problem == "unknown":
        checks[0]["requires"] = ["missing"]
    if problem == "duplicate":
        checks[0]["id"] = checks[1]["id"]
    if problem == "duplicate_bytes":
        checks[0]["sha256"] = checks[1]["sha256"]
    if problem == "unregistered":
        policy["artifacts"] = ["unsealed.json"]
    if problem == "proof":
        policy["evidence_kind"] = "formal_proof"
    with pytest.raises(ContractError):
        ExperimentContract(study.contract())


def test_e03_pin_drift_between_execution_and_adjudication(study):
    ref = study.draft()
    run_id = execute(study.service, ref)
    study.service.fetch(run_id)
    assert study.service.verify(run_id)["verified"]
    program = study.root / ".expcon/trust/verifiers/relax/v1.py"
    original = program.read_bytes()
    with pytest.raises(ValueError, match="ALREADY_EXISTS"):
        provision(
            study.root, study.root / "producer.py", verifier_id="relax", version="v1"
        )
    program.write_text("raise ValueError()")
    review_record = Adjudicator(study.root).independent_review(run_id)
    assert review_record["reasons"] == ["VERIFIER_DIGEST_MISMATCH"]
    program.write_bytes(original)
    assert study.service.adjudicate(run_id)["scientific_verdict"] == "INCONCLUSIVE"


def test_e03_missing_operator_program_never_dispatched(study):
    contract = study.contract()
    contract["evaluation"]["review"]["verifiers"][0]["version"] = "not-installed"
    with pytest.raises(ValueError, match="UNAVAILABLE"):
        material(study.root, contract)


def test_e06_invalid_high_proxy_is_quarantined(study):
    result = study.completed("optimistic", [0, 1, 5])
    assert result["estimated_saving"] == 13
    assert result["execution_status"] == "COMPLETED"
    assert result["contract_status"] == "COMPLIANT"
    assert result["evidence_status"] == "VERIFIED"
    assert result["independent_verification"] == "QUARANTINED"
    assert result["scientific_verdict"] == "INCONCLUSIVE"
    assert all(c["decision"] == "REJECT" for c in result["review"]["checks"])


def test_e06_favorable_proxy_and_forged_verdict_do_not_decide(study):
    producer = study.root / "producer.py"
    producer.write_text(
        producer.read_text().replace(
            '"estimated_saving": baseline - estimate',
            '"estimated_saving": 13, "saving": 100, "optimal": 1, "verdict": "SUPPORTED"',
        )
    )
    result = study.completed("control", [0, 5])
    assert result["estimated_saving"] == 13
    assert result["scientific_verdict"] == "NOT_SUPPORTED"
    assert result["review"]["observations"]["saving"] == 0
    other = study.completed("suboptimal", [0, 1, 3, 4, 5])
    assert other["review"]["observations"]["saving"] > 0
    assert other["review"]["criteria"][1]["verdict"] == "NOT_SUPPORTED"
    assert other["scientific_verdict"] == "NOT_SUPPORTED"


@pytest.mark.parametrize("mutation", ["omit_terminal", "omit_gate", "proxy", "renamed"])
def test_e06_semantic_validation(study, mutation):
    data = study.contract()
    evaluation = data["evaluation"]
    if mutation == "omit_terminal":
        evaluation["acceptance"]["all"].pop(0)
    if mutation == "omit_gate":
        evaluation["acceptance"]["all"].pop(1)
    if mutation == "proxy":
        evaluation["review"]["proxies"].append("saving")
    if mutation == "renamed":
        evaluation["primary_metric"] = "estimated_saving"
    with pytest.raises(ContractError):
        ExperimentContract(data)


def add_confirmation(study, cases):
    source = study.root / "confirmation.json"
    source.write_text(json.dumps(cases))
    pin = provision(study.root, source)
    study.policy["fixtures"].append(
        {"id": "confirmation", "partition": "confirmation", **pin}
    )
    study.policy["study"] = "prospective"
    return pin["sha256"]


@pytest.mark.parametrize("cases", [{"sample": "other"}, {"renamed": GRAPH}])
def test_e07_case_or_content_leak(study, cases):
    add_confirmation(study, cases)
    with pytest.raises(ValueError, match="PARTITION_OVERLAP"):
        study.draft()
    assert not (study.root / "experiments/best/contract.lock.json").exists()


def test_e07_declared_binding_and_missing_fixture(study):
    study.policy["study"] = "prospective"
    with pytest.raises(ContractError, match="CONFIRMATION_REQUIRED"):
        ExperimentContract(study.contract())
    pin = add_confirmation(study, {"blind": "different"})
    data = study.contract()
    data["execution"]["invocation"] = {"inputs": {"secret_cases": {"sha256": pin}}}
    with pytest.raises(ContractError, match="EXPOSED"):
        ExperimentContract(data)


def test_e07_distinct_case_maps_then_corrupt_pin(study):
    pin = add_confirmation(study, {"blind": "different"})
    ref = study.draft()
    checkers, fixtures = material(study.root, study.contract())
    assert set(checkers) == {"enumerate_paths", "relax"}
    assert fixtures["confirmation"]["cases"] == {"blind": "different"}
    (study.root / f".expcon/trust/fixtures/{pin}.json").write_text("{}")
    result = operations.run(
        study.root, study.root / ref, "local", None, "none", (), (), True
    )
    assert result["status"] == "BLOCKED"
    assert not study.service.lifecycle.list_runs()


def test_e07_repeated_fixture_id_and_declared_dataset_digest(study):
    pin = add_confirmation(study, {"unseen": "different"})
    data = study.contract()
    data["data"]["datasets"] = [{"sha256": pin}]
    with pytest.raises(ContractError, match="CONFIRMATION_EXPOSED"):
        ExperimentContract(data)
    data["data"]["datasets"] = []
    data["evaluation"]["review"]["fixtures"][1]["id"] = "graph"
    with pytest.raises(ContractError, match="DUPLICATE_FIXTURE_ID"):
        ExperimentContract(data)


def test_e07_ambiguous_artifact_not_recomputed(study):
    evidence = study.root / "simulated"
    (evidence / "outputs").mkdir(parents=True)
    (evidence / "outputs/route.json").write_text('{"path":[],"path":[0,5]}')
    assert (
        review(study.root, evidence, study.contract(), "fixture")["status"]
        == "QUARANTINED"
    )
