"""E13. Exercise real local deadlines, worker-owned stop and recovery."""

import fcntl
import json
import time
from pathlib import Path

import click
import pytest
import yaml
from click.testing import CliRunner

from expcon.cli import main
from expcon.contract.contract import ContractError, ExperimentContract
from expcon.contract.operations import diff_experiment
from expcon.demo import execute, finish, freeze
from expcon.evidence.comparison import resources
from expcon.runner.runtime import runtime_limit
from expcon.service import operations
from expcon.service.controller import ExperimentService
from expcon.util.json_io import atomic_json
from expcon_mcp.server import create_server


@pytest.mark.parametrize("bad", [None, False, True, 0, -1, 1.0, 1.25, "10", 2**31])
def test_e13_reject_invalid_limit(study, bad):
    data = study.contract()
    data["execution"]["max_runtime_seconds"] = bad
    with pytest.raises(ContractError):
        ExperimentContract(data)


def test_e13_local_only(study):
    data = study.contract()
    data["execution"].update(max_runtime_seconds=1, allowed_backends=["kaggle"])
    with pytest.raises(ContractError, match="REQUIRES_LOCAL"):
        ExperimentContract(data)
    data["execution"]["allowed_backends"].append("local")
    ref = freeze(study.service, data)
    with pytest.raises(ValueError, match="RUNTIME_LIMIT_REQUIRES_LOCAL"):
        study.service.run(ref, "remote", backend="kaggle")
    blocked = operations.run(
        study.root, study.root / ref, "kaggle", None, "none", (), (), True
    )
    assert blocked["reason"] == "RUNTIME_LIMIT_REQUIRES_LOCAL"
    assert not study.service.lifecycle.list_runs()


def test_e13_draft_option_and_immutable_limit(study, monkeypatch):
    monkeypatch.chdir(study.root)
    runner = CliRunner()
    args = ["init", "--name", "Timed", "--title", "Test", "--max-runtime-seconds"]
    assert runner.invoke(main, [*args, "0"]).exit_code
    assert runner.invoke(main, [*args, "900"]).exit_code == 0
    new = study.service.inspect("experiments/timed_v001")["contract"]
    assert new["schema_version"] == 1
    assert runtime_limit(new["execution"]) == 900
    data = study.contract()
    data["execution"]["max_runtime_seconds"] = 8
    ref = freeze(study.service, data)
    path = study.root / ref
    data["execution"]["max_runtime_seconds"] = 30
    (path / "EXPERIMENT.yaml").write_text(yaml.safe_dump(data))
    assert diff_experiment(path)["divergence_detected"]
    with pytest.raises(ValueError, match="DIVERGED"):
        study.service.run(ref, "late")


def two_stages(study, limit):
    (study.root / "setup.py").write_text("import time\ntime.sleep(1.2)\n")
    (study.root / "never.py").write_text("pass\n")
    producer = study.root / "producer.py"
    producer.write_text(producer.read_text() + "\nimport time\ntime.sleep(1.2)\n")
    spec = study.contract()
    spec["execution"].update(
        max_runtime_seconds=limit,
        source={"entrypoint": "producer.py", "include": []},
        stages=[
            {"id": "cleanup", "entrypoint": "never.py", "requires": ["measure"]},
            {"id": "measure", "entrypoint": "producer.py", "requires": ["setup"]},
            {"id": "setup", "entrypoint": "setup.py"},
        ],
    )
    return freeze(study.service, spec)


def assert_blocked(study, run_id, reason):
    service = ExperimentService(study.root)
    status = service.status(run_id)
    assert status["state"] == "FAILED_EXECUTION"
    assert status["runtime"]["outcome"] == reason
    assert service.lifecycle.get_run_events(run_id)[-1]["reason"] == reason
    with pytest.raises(click.ClickException):
        service.fetch(run_id)
    decision = service.adjudicate(run_id)
    assert decision["execution_status"] == "FAILED"
    assert decision["scientific_verdict"] == "INCONCLUSIVE"
    assert decision["details"]["runtime"]["outcome"] == reason
    assert not service.result(run_id)["adjudication_current"]


def test_e13_one_deadline_across_stages_and_no_partial_promotion(study):
    ref = two_stages(study, 2)
    result = operations.run(
        study.root, study.root / ref, "local", None, "none", (), (), True
    )
    assert result["status"] == "ERROR"
    run_id = result["run_id"]
    assert 2 <= result["runtime"]["elapsed_seconds"] < 8
    assert result["runtime"]["stage_id"] == "measure"
    stages = study.service.lifecycle.run_dir(run_id) / "stages"
    assert (stages / "measure/metrics.json").is_file()
    assert not (stages / "cleanup").exists()
    receipt = json.loads((stages / "measure/process.json").read_bytes())
    assert receipt["exception"] == "TIMED_OUT"
    assert_blocked(study, run_id, "TIMED_OUT")


def test_e13_generous_limit_sealed_receipt(study):
    ref = two_stages(study, 15)
    run_id = execute(study.service, ref)
    assert finish(study.service, ref, run_id)["scientific_verdict"] == "SUPPORTED"
    status = study.service.status(run_id)
    runtime = status["runtime"]
    assert runtime["outcome"] == "COMPLETED" and runtime["max_runtime_seconds"] == 15
    assert 2.4 <= runtime["elapsed_seconds"] < 15
    assert runtime["remaining_seconds"] > 0 and runtime["default_stage_seconds"] is None
    assert runtime == resources(study.root, run_id)["runtime"]
    assert runtime == study.service.result(run_id)["adjudication"]["details"]["runtime"]
    with pytest.raises(ValueError, match="RUN_NOT_ACTIVE"):
        study.service.stop(run_id)


def test_e13_no_limit_preserves_historical_default(study):
    result = study.completed()
    status = study.service.status(result["run_id"])["runtime"]
    assert status["default_stage_seconds"] == 300
    assert status["max_runtime_seconds"] is None
    assert status["remaining_seconds"] is None


def wait_for(service, run_id, condition):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        state = service.status(run_id)
        if condition(state):
            return state
        time.sleep(0.05)
    pytest.fail(f"Run did not reach requested state: {state}")


def child_holds_lock(stage):
    # The child alone owns this lock. Check liveness without guessing a sleep
    # interval or reading a stale PID from a file.
    try:
        with (stage / "child.lock").open("r") as probe:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def with_long_running_child(study, limit):
    producer = study.root / "producer.py"
    child = (
        "from pathlib import Path\nimport sys,time,fcntl\n"
        "directory=Path(sys.argv[1])\nlock=(directory/'child.lock').open('w')\n"
        "fcntl.flock(lock,fcntl.LOCK_EX)\n(directory/'locked').touch()\ntime.sleep(30)\n"
        "(directory/'survived').touch()\n"
    )
    producer.write_text(
        producer.read_text()
        + "\nimport subprocess,time\n"
        + f"subprocess.Popen([sys.executable,'-c',{child!r},str(output)])\n"
        + "time.sleep(30)\n"
    )
    data = study.contract()
    data["execution"]["max_runtime_seconds"] = limit
    return freeze(study.service, data)


def test_e13_deadline_stops_a_child_after_early_output(study):
    ref = with_long_running_child(study, 2)
    result = operations.run(
        study.root, study.root / ref, "local", None, "none", (), (), True
    )
    assert result["status"] == "ERROR"
    run_id = result["run_id"]
    stage = study.service.lifecycle.run_dir(run_id) / "stages/estimate"
    assert (stage / "metrics.json").exists() and (stage / "locked").exists()
    assert not child_holds_lock(stage) and not (stage / "survived").exists()
    assert not result["runtime"]["stop_requested"]
    assert_blocked(study, run_id, "TIMED_OUT")


async def test_e13_manual_stop_from_fresh_client_and_process_group(study, monkeypatch):
    monkeypatch.chdir(study.root)
    ref = with_long_running_child(study, 12)
    cli = CliRunner()
    args = ["run", ref, "--detach", "--idempotency-key", "stop-one", "--json"]
    response = cli.invoke(main, args)
    assert response.exit_code == 0, response.output
    run_id = json.loads(response.output)["run_id"]
    assert json.loads(cli.invoke(main, args).output)["run_id"] == run_id
    stage = study.service.lifecycle.run_dir(run_id) / "stages/estimate"
    # A runtime receipt first exists during setup with stage_id=None. A child
    # can start after that snapshot was read, before this client receives it.
    active = wait_for(
        study.service,
        run_id,
        lambda s: (
            (s.get("runtime") or {}).get("outcome") == "RUNNING"
            and s["runtime"]["stage_id"] == "estimate"
            and child_holds_lock(stage)
        ),
    )
    assert 0 < active["runtime"]["remaining_seconds"] <= 12
    assert active["runtime"]["stage_id"] == "estimate"
    server = create_server(str(study.root))
    request = (await server.call_tool("experiment_stop", {"run_id": run_id}))[1]
    assert request["status"] == "STOP_REQUESTED"
    repeated = cli.invoke(main, ["stop", run_id, "--json"])
    assert repeated.exit_code == 0
    assert json.loads(repeated.output)["requested_at"] == request["requested_at"]
    result = wait_for(
        ExperimentService(study.root),
        run_id,
        lambda s: s.get("state") == "FAILED_EXECUTION" and not child_holds_lock(stage),
    )
    assert result["runtime"]["stop_requested"]
    assert (
        json.loads(cli.invoke(main, ["status", run_id, "--json"]).output)["runtime"][
            "outcome"
        ]
        == "CANCELLED"
    )
    assert study.service.stop(run_id)["status"] == "CANCELLED"
    assert_blocked(study, run_id, "CANCELLED")
    assert (stage / "child.lock").exists()
    assert not (stage / "survived").exists()
    assert len(study.service.lifecycle.list_runs()) == 1


def test_e13_pre_dispatch_stop_and_other_runs_unaffected(study):
    ref = study.draft()
    queued = "run-waiting"
    atomic_json(
        study.root / ".expcon/requests/dummy.json",
        {"status": "QUEUED", "run_id": queued, "request": {"backend": "local"}},
    )
    assert study.service.stop(queued)["status"] == "STOP_REQUESTED"
    result = operations.run(
        study.root,
        study.root / ref,
        "local",
        None,
        "none",
        (),
        (),
        True,
        reserved_run_id=queued,
    )
    assert result["runtime"]["outcome"] == "CANCELLED"
    assert not (study.service.lifecycle.run_dir(queued) / "stages").exists()
    assert_blocked(study, queued, "CANCELLED")
    run = execute(study.service, ref)
    assert finish(study.service, ref, run)["scientific_verdict"] == "SUPPORTED"


def test_e13_unknown_and_remote_stop_refused(study):
    with pytest.raises(ValueError, match="RUN_NOT_FOUND"):
        study.service.stop("unknown")
    run = study.service.lifecycle.create_run("test", "v001", "kaggle")
    with pytest.raises(ValueError, match="STOP_REQUIRES_LOCAL"):
        study.service.stop(run.run_id)
    assert not list(Path(study.root).rglob("stop-request.json"))


def test_e13_stop_racing_timeout_observes_selected_outcome(study):
    from expcon.runner.runtime import LocalRuntime

    run = study.service.lifecycle.create_run("Timing", "v001", "local")
    directory = study.service.lifecycle.run_dir(run.run_id)
    runtime = LocalRuntime(
        directory, {"allowed_backends": ["local"], "max_runtime_seconds": 10}
    )
    # The worker detected the deadline but has not finished draining its child.
    assert not runtime.check(deadline=runtime.started)
    request = study.service.stop(run.run_id)
    assert request["status"] == "STOP_REQUESTED"
    observed = runtime.finish(False)
    assert observed["outcome"] == "TIMED_OUT" and observed["stop_requested"]
    retry = study.service.stop(run.run_id)
    assert retry["requested_at"] == request["requested_at"]
    assert retry["status"] == "TIMED_OUT"
