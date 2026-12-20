import json
from pathlib import Path

from click.testing import CliRunner

from expcon.cli import main
from expcon.service.controller import ExperimentService
from expcon_mcp.server import create_server


async def invoke(server, name, **kwargs):
    result = await server.call_tool(name, kwargs)
    return result[1] if isinstance(result, tuple) else json.loads(result[0].text)


async def test_e11_all_prior_tool_signatures_and_operator_boundary(tmp_path):
    server = create_server(str(tmp_path))
    snapshot = Path(__file__).parents[1] / "mcp/fixtures/inputs-v0.2.0.json"
    old = json.loads(snapshot.read_text())
    tools = {t.name: t.inputSchema for t in await server.list_tools()}
    catalog = json.loads(
        (
            Path(__file__).parents[2] / "docs/agent-integrations/expcon-tools-v2.json"
        ).read_text()
    )
    assert catalog["tools"] == {
        t.name: {"inputSchema": t.inputSchema, "outputSchema": t.outputSchema}
        for t in await server.list_tools()
    }
    assert (
        catalog["capabilities"] == (await invoke(server, "expcon_doctor"))["protocol"]
    )
    assert len(old) == 23
    assert {name: tools[name] for name in old} == old
    assert set(tools) - set(old) == {
        "experiment_stop",
        "expcon_schema",
        "experiment_review",
        "experiment_resources",
        "experiment_compare",
        "research_prior",
        "campaign_prepare",
        "campaign_register",
        "campaign_inspect",
        "campaign_checkpoint",
        "campaign_run",
    }
    assert (await invoke(server, "expcon_doctor"))["protocol"][
        "tool_schema"
    ] == "expcon-tools-v2"
    request = await server.call_tool("expcon_schema", {"name": "../../outside"})
    assert request[1]["code"] == "UNKNOWN_SCHEMA"


async def test_e11_old_tools_surface_actionable_admission_errors(study):
    server = create_server(str(study.root))
    ref = "experiments/best"
    await invoke(server, "experiment_init", experiment=ref, contract=study.contract())
    blocked = await invoke(
        server, "experiment_run", experiment=ref, idempotency_key="attempt"
    )
    assert blocked["code"] == "FROZEN_EXPERIMENT_REQUIRED"
    assert blocked["tool_schema"] == "expcon-tools-v2" and blocked["hint"]
    assert not study.service.lifecycle.list_runs()


async def test_e11_campaign_lifecycle_and_feedback(study):
    plan = study.plan()
    server = create_server(str(study.root))
    prepared = await invoke(server, "campaign_prepare", plan=plan)
    status = await invoke(
        server, "campaign_register", plan=plan, expected_plan_id=prepared["plan_id"]
    )
    assert status["status"] == "REGISTERED"
    blocked = await invoke(server, "campaign_run", campaign_id="routes", arm="followup")
    assert blocked["code"] == "ARM_NOT_ELIGIBLE" and blocked["hint"]
    ids = []
    for arm in ["base", "followup"]:
        assert (await invoke(server, "campaign_inspect", campaign_id="routes"))[
            "eligible"
        ] == [arm]
        request = await invoke(server, "campaign_run", campaign_id="routes", arm=arm)
        run_id = request["run_id"]
        ids.append(run_id)
        await invoke(server, "experiment_fetch", run_id=run_id)
        assert (await invoke(server, "experiment_verify", run_id=run_id))["verified"]
        assert (await invoke(server, "experiment_review", run_id=run_id))[
            "status"
        ] == "AGREED"
        await invoke(server, "experiment_adjudicate", run_id=run_id)
        assert (await invoke(server, "experiment_result", run_id=run_id))[
            "adjudication_current"
        ]
        assert (await invoke(server, "experiment_resources", run_id=run_id))[
            "observations"
        ] == "SEALED"
        server = create_server(str(study.root))
    assert (await invoke(server, "campaign_checkpoint", campaign_id="routes"))[
        "decision"
    ] == "PROMOTE"
    assert (await invoke(server, "research_prior", family="paths"))["count"] == 2
    comparison = await invoke(
        server,
        "experiment_compare",
        reference=ids[0],
        candidate=ids[1],
        output="route.json",
    )
    assert comparison["byte_equivalent"] is False


def test_e11_cli_demo_recovery_and_install(tmp_path, monkeypatch):
    runner = CliRunner()
    root = tmp_path / "demo"
    result = runner.invoke(main, ["demo", "--workspace", str(root), "--json"])
    assert result.exit_code == 0, result.output
    runs = json.loads(result.output)["runs"]
    assert [(r["independent_verification"], r["scientific_verdict"]) for r in runs] == [
        ("QUARANTINED", "INCONCLUSIVE"),
        ("AGREED", "SUPPORTED"),
    ]
    assert runner.invoke(main, ["demo", "--workspace", str(root)]).exit_code != 0
    monkeypatch.chdir(root)
    assert json.loads(runner.invoke(main, ["prior", "--json"]).output)["count"] == 2
    history = json.loads(runner.invoke(main, ["history", "--json"]).output)
    assert history["proposals"]["items"][1]["successor_of"] == runs[0]["run_id"]
    assert history["decisions"]["items"][1]["referenced_runs"] == [runs[1]["run_id"]]
    assert {r["run_id"] for r in history["runs"]["items"]} == {
        r["run_id"] for r in runs
    }
    assert runner.invoke(main, ["review", runs[0]["run_id"], "--json"]).exit_code == 1
    assert runner.invoke(main, ["review", runs[1]["run_id"], "--json"]).exit_code == 0
    assert len(ExperimentService(root).history()["decisions"]["items"]) == 2
    for cmd in ("resources", "result", "archive"):
        output = runner.invoke(main, [cmd, runs[1]["run_id"], "--json"])
        assert output.exit_code == 0, output.output
    archive = json.loads(output.output)["archive_id"]
    assert runner.invoke(main, ["verify-archive", archive, "--json"]).exit_code == 0
    assert (
        runner.invoke(
            main,
            ["compare", runs[0]["run_id"], runs[1]["run_id"], "--output", "route.json"],
        ).exit_code
        == 0
    )
    target = tmp_path / "skills"
    target.mkdir()
    args = ["skill", "install", "--target", str(target), "--json"]
    installed = json.loads(runner.invoke(main, args).output)
    assert installed["compatibility"]["supported_contract_schema"] == [1, 2]
    local = target / "experiment-contract/SKILL.md"
    local.write_text("local changes")
    assert runner.invoke(main, args).exit_code != 0
    assert local.read_text() == "local changes"
    assert runner.invoke(main, [*args, "--replace"]).exit_code == 0


def test_e11_cli_campaign_and_operator_provisioning(study, monkeypatch):
    monkeypatch.chdir(study.root)
    runner = CliRunner()
    plan = study.plan()
    Path("plan.json").write_text(json.dumps(plan))

    def call(*args):
        result = runner.invoke(main, [*args, "--json"])
        assert result.exit_code == 0, result.output
        return json.loads(result.output)

    assert call("verifier", "install", "relax.py", "--id", "relax", "--version", "v1")[
        "sha256"
    ]
    assert call("verifier", "fixture", "graph.json")["sha256"]
    preview = call("campaign", "prepare", "plan.json")
    assert (
        call("campaign", "register", "plan.json", "--expect", preview["plan_id"])[
            "status"
        ]
        == "REGISTERED"
    )
    assert call("campaign", "inspect", "routes")["eligible"] == ["base"]
    assert call("campaign", "checkpoint", "routes")["attempts"] == 0
    assert call("campaign", "run", "routes", "base")["status"] == "COMPLETED"


def test_e11_cli_freeze_and_verification_bind_reviewed_candidate(study, monkeypatch):
    monkeypatch.chdir(study.root)
    ref = "experiments/best"
    study.service.init(ref, study.contract())
    cli = CliRunner()

    def step(*args, expected=0):
        study.service.validate(ref)
        result = cli.invoke(main, [*args, "--json"])
        assert result.exit_code == expected, result.output
        return json.loads(result.output)

    assert study.service.inspect(ref)["state"] == "DRAFT"
    first = step("preflight", ref)["bundle_id"]
    producer = study.root / "producer.py"
    producer.write_text(producer.read_text() + "\n# revised before freeze\n")
    mismatch = step("freeze", ref, "--expect", first, expected=1)
    assert "CANDIDATE_CHANGED" in mismatch["error"]
    assert not (study.root / ref / "contract.lock.json").exists()
    reviewed = step("preflight", ref)["bundle_id"]
    assert first != reviewed == study.service.preflight(ref)["candidate_id"]
    step("freeze", ref, "--expect", reviewed)
    assert not step("diff", ref)["divergence_detected"]
    bundle = step("bundle", ref)
    assert bundle["bundle_id"] == reviewed
    wrong = step("verify-bundle", bundle["bundle_path"], "--expect", first, expected=1)
    assert wrong["status"] == "FAIL" and not wrong["trusted_identity"]
    verified = step("verify-bundle", bundle["bundle_path"], "--expect", reviewed)
    assert verified["status"] == "PASS" and verified["trusted_identity"]
