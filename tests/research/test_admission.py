"""Trust boundary checks using disposable local runs."""

import json
from pathlib import Path

import click
import pytest

from expcon.adjudication.adjudication import Adjudicator
from expcon.contract.contract import ContractError, load_contract
from expcon.contract.operations import ContractOperationError
from expcon.demo import execute, freeze
from expcon.runner.inputs import content_identity
from expcon.service import operations
from expcon.verification.policy import provision


@pytest.mark.parametrize("suffix", [".yaml", ".json"])
def test_e02_explicit_contract_duplicates_rejected(study, suffix):
    raw = json.dumps(study.contract())
    document = study.root / f"contract{suffix}"
    document.write_text(
        raw.replace('"threshold": 0', '"threshold": 999, "threshold": 0')
    )
    with pytest.raises(ContractError, match="Duplicate|AMBIGUOUS"):
        load_contract(document)


def test_e02_verification_report_change_blocks_direct_adjudication(study):
    ref = study.draft()
    run_id = execute(study.service, ref)
    study.service.fetch(run_id)
    assert study.service.verify(run_id)["verified"]
    run = study.service.lifecycle.load_run(run_id)
    (study.root / run.metadata["verification_path"]).write_text("{}")
    with pytest.raises(ValueError, match="VERIFIED_EVIDENCE_REQUIRED"):
        Adjudicator(study.root).independent_review(run_id)
    assert study.service.adjudicate(run_id)["scientific_verdict"] == "INCONCLUSIVE"
    assert not study.service.result(run_id)["adjudication_current"]
    # Fresh verification is explicit. The selected evidence has not changed.
    assert study.service.verify(run_id)["verified"]
    assert study.service.adjudicate(run_id)["scientific_verdict"] == "SUPPORTED"


def test_e02_fetch_rejects_output_link_before_copy(study):
    ref = study.draft()
    run_id = execute(study.service, ref)
    directory = study.service.lifecycle.run_dir(run_id)
    link = directory / "stages/estimate/unexpected"
    link.symlink_to(study.root / "graph.json")
    with pytest.raises(click.ClickException, match="UNSAFE_PATH"):
        study.service.fetch(run_id)
    assert not list((directory / "fetches").rglob("unexpected"))
    assert not study.service.lifecycle.load_run(run_id).metadata.get("evidence_seals")


def confirmation_tree(study):
    directory = study.root / "fixtures"
    directory.mkdir()
    source = directory / "tests.json"
    source.write_text('{"unique": "not in development"}')
    pin = provision(study.root, source)
    study.policy["fixtures"].append(
        {"id": "unseen", "partition": "confirmation", **pin}
    )
    study.policy["study"] = "prospective"
    return directory


def test_e07_confirmation_disallowed_in_declared_source(study):
    confirmation_tree(study)
    spec = study.contract()
    spec["execution"]["source"] = {"entrypoint": "producer.py", "include": ["fixtures"]}
    with pytest.raises(ContractOperationError, match="CONFIRMATION_EXPOSED"):
        freeze(study.service, spec)


@pytest.mark.parametrize("role", ["dataset", "config", "nested_config", "lock"])
def test_e07_confirmation_disallowed_in_declared_files(study, role):
    source = confirmation_tree(study) / "tests.json"
    spec = study.contract()
    ref = "experiments/holdout"
    destination = "renamed.json"
    if role == "dataset":
        spec["data"]["datasets"] = [{"path": destination}]
    elif role == "config":
        spec["execution"]["configs"] = [destination]
    elif role == "nested_config":
        destination = "configs/nested/other.json"
    else:
        destination = "fixtures/tests.json"
        spec["environment"]["dependency_lock"] = {
            "path": destination,
            "sha256": study.policy["fixtures"][-1]["sha256"],
        }
    study.service.init(ref, spec)
    if role != "lock":
        target = study.root / ref / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    study.service.inspect(ref)
    with pytest.raises(ContractOperationError, match="CONFIRMATION_EXPOSED"):
        study.service.validate(ref)
    assert not (study.root / ref / "contract.lock.json").exists()
    assert not study.service.lifecycle.list_runs()


def test_e07_confirmation_disallowed_in_input_tree(study):
    directory = confirmation_tree(study)
    spec = study.contract()
    spec["execution"]["invocation"] = {
        "inputs": {
            "training": {
                "kind": "directory",
                "sha256": content_identity(directory)["sha256"],
            }
        }
    }
    ref = freeze(study.service, spec)
    with pytest.raises(ValueError, match="CONFIRMATION_EXPOSED"):
        operations.run(
            study.root,
            study.root / ref,
            "local",
            None,
            "none",
            (f"training={directory}",),
            (),
            True,
        )
    assert not study.service.lifecycle.list_runs()


def test_e07_disjoint_config_and_dataset_are_valid_through_preflight(study):
    confirmation_tree(study)
    spec = study.contract()
    spec["data"]["datasets"] = [{"path": "observed.json"}, "external-name"]
    spec["execution"]["configs"] = ["recipe.json"]
    ref = "experiments/review"
    study.service.init(ref, spec)
    for filename in ("recipe.json", "observed.json"):
        (study.root / ref / filename).write_text('{"training":"example"}')
    study.service.inspect(ref)
    study.service.validate(ref)
    assert study.service.preflight(ref)["status"] == "PASS"


@pytest.mark.parametrize(
    ("create", "error"),
    [(True, "DATASET_DIGEST_MISMATCH"), (False, "DECLARED_DATASET_UNAVAILABLE")],
)
def test_e07_local_dataset_path_must_agree_with_declared_identity(study, create, error):
    spec = study.contract()
    spec["data"]["datasets"] = [{"path": "training.json", "sha256": "0" * 64}]
    ref = "experiments/review"
    study.service.init(ref, spec)
    if create:
        (study.root / ref / "training.json").write_text('{"training":"example"}')
    study.service.inspect(ref)
    with pytest.raises(ContractOperationError, match=error):
        study.service.validate(ref)


@pytest.mark.parametrize("field", ["dataset", "config"])
def test_e07_ambiguous_declared_file_list_refused(study, field):
    confirmation_tree(study)
    spec = study.contract()
    if field == "dataset":
        spec["data"]["datasets"] = {"test": {"path": "role.json"}}
    else:
        spec["execution"]["configs"] = "role.json"
    with pytest.raises(ContractError):
        study.service.init("experiments/ambiguous", spec)


def test_e08_bad_checker_blocks_before_reservation(study):
    study.register(study.plan())
    checker = study.root / ".expcon/trust/verifiers/relax/v1.py"
    checker.write_text("raise ValueError()")
    with pytest.raises(ValueError, match="VERIFIER_DIGEST_MISMATCH"):
        study.campaign.run("routes", "base")
    assert study.campaign.inspect("routes")["attempts"] == 0


def test_e11_draft_and_backend_rejected_before_queue(study):
    service = study.service
    ref = "experiments/best"
    service.init(ref, study.contract())
    with pytest.raises(ValueError, match="FROZEN_EXPERIMENT_REQUIRED"):
        service.run(ref, "key")
    service.freeze(ref, service.preflight(ref)["candidate_id"])
    with pytest.raises(ValueError, match="VERIFIED_BUNDLE_REQUIRED"):
        service.run(ref, "key")
    service.bundle(ref)
    with pytest.raises(ValueError, match="BACKEND_NOT_ALLOWED"):
        service.run(ref, "key", backend="kaggle")
    assert not Path(study.root, ".expcon/requests").exists()
