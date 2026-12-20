"""CLI entry points for research controls. All decisions live in the application layer."""

from __future__ import annotations

import json
from pathlib import Path

import click

from expcon.adjudication.adjudication import Adjudicator
from expcon.campaign import Campaign
from expcon.cli.commands import _output
from expcon.demo import demonstrate
from expcon.evidence.archive import export_run, verify_archive
from expcon.evidence.comparison import compare, resources
from expcon.service.controller import ExperimentService
from expcon.service.protocol import response
from expcon.util.path import find_workspace_root
from expcon.verification.policy import provision, strict_json


def emit(result: dict, as_json: bool) -> None:
    _output(result, as_json)
    if result.get("status") in {"BLOCKED", "ERROR", "FAIL", "QUARANTINED"}:
        raise click.exceptions.Exit(1)


def _show_zlib(report: dict) -> None:
    live = report["mode"] == "live"
    mode = "Live Rattle binaries" if live else "Recorded streams (Rattle did not run)"
    click.echo(f"EXPCON   •   Rattle zlib   •   {mode}")
    click.echo("Can a complete stream restore every byte and take less space?")
    click.echo("The demo removes one checksum byte from the first stream.")
    for row in report["runs"]:
        receipt = row["receipt"]
        click.echo(
            f"\n{row['arm']}   {row['input_bytes']} → {row['stream_bytes']} bytes"
            f"   apparent saving {row['estimated_saving']:+d}"
        )
        prefix = "matched" if row["prefix_matches"] else "differed"
        click.echo(
            f"  Text {prefix}   Rattle decoder exit {receipt['decoder_exit']}"
            f"   evidence {row['evidence_status']}"
        )
        check = row["review"]["checks"][0]
        if check["decision"] == "REJECT":
            note = check["reason"]
        else:
            saving = check["observations"]["saved_bytes"]
            note = f"Saved {saving} bytes" if saving > 0 else f"Grew by {-saving} bytes"
        click.echo(
            f"  {note}   {row['independent_verification']} / {row['scientific_verdict']}"
        )
    click.echo(f"\nHistory retained in {report['workspace']}")
    click.echo("From that directory run expcon prior --json")


@click.command("demo")
@click.argument(
    "example", type=click.Choice(["routes", "rattle-zlib"]), default="routes"
)
@click.option(
    "--rattle-bin",
    type=click.Path(path_type=Path),
    help="Run the pinned native tools from bazel-bin/examples/zlib. Omit to replay recorded streams.",
)
@click.option(
    "--workspace",
    type=click.Path(path_type=Path),
    default="expcon-demo",
    show_default=True,
)
@click.option("--json", "as_json", is_flag=True)
def demo_cmd(example, rattle_bin, workspace, as_json):
    """Run the route study (default) or the Rattle zlib study in a new directory."""
    if rattle_bin is not None and example != "rattle-zlib":
        raise click.UsageError("--rattle-bin requires the rattle-zlib example.")
    if workspace.exists() or workspace.is_symlink():
        raise click.ClickException(
            "Choose a new directory. Existing demo history is protected."
        )
    if example == "rattle-zlib":
        from expcon.zlib_demo import HINTS, demonstrate_zlib

        report = response(demonstrate_zlib, workspace, rattle_bin)
        if report.get("code") in HINTS:
            report["hint"] = HINTS[report["code"]]
        if as_json or report.get("status") == "BLOCKED":
            emit(report, as_json)
        else:
            _show_zlib(report)
        return
    report = demonstrate(workspace)
    if as_json:
        _output(report, True)
        return
    click.echo("EXPCON   •   Scripted route search   •   Local CPU")
    for row in report["runs"]:
        click.echo(
            f"\n{row['experiment']}   frozen {row['contract_hash'][:12]}   {row['run_id']}"
        )
        click.echo(f"  Estimated saving  {row['estimated_saving']}")
        click.echo(
            f"  {row['execution_status']} / {row['contract_status']} / {row['evidence_status']}"
        )
        for check in row["review"]["checks"]:
            note = check.get("reason") or json.dumps(
                check["observations"], sort_keys=True
            )
            click.echo(f"  {check['id']}  {check['decision']}  {note}")
        click.echo(f"  {row['independent_verification']} / {row['scientific_verdict']}")
        if row["independent_verification"] == "QUARANTINED":
            click.echo("  Registering successor with a different route")
    click.echo(f"\nHistory retained in {report['workspace']}")
    click.echo("From that directory run expcon prior --json")


@click.group("verifier")
def verifier_cmd():
    """Provision operator-reviewed programs and JSON fixtures."""


@verifier_cmd.command("install")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--id", "identifier", required=True)
@click.option("--version", required=True)
@click.option("--json", "as_json", is_flag=True)
def install(source, identifier, version, as_json):
    """Trust a specific Python checker on this host. Review its code first."""
    emit(
        response(
            provision,
            find_workspace_root(),
            source,
            verifier_id=identifier,
            version=version,
        ),
        as_json,
    )


@verifier_cmd.command("fixture")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--json", "as_json", is_flag=True)
def fixture(source, as_json):
    """Retain a named JSON case map by content digest."""
    emit(response(provision, find_workspace_root(), source), as_json)


@click.command("stop")
@click.argument("run_id")
@click.option("--json", "as_json", is_flag=True)
def stop_cmd(run_id, as_json):
    """Request a manual stop for a local run. Confirm the outcome with status."""
    emit(response(ExperimentService(find_workspace_root()).stop, run_id), as_json)


@click.command("review")
@click.argument("run_id")
@click.option("--json", "as_json", is_flag=True)
def review_cmd(run_id, as_json):
    """Recompute reviewed observations from verified evidence or read the pinned review."""
    emit(
        response(Adjudicator(find_workspace_root()).independent_review, run_id), as_json
    )


@click.command("result")
@click.argument("run_id")
@click.option("--json", "as_json", is_flag=True)
def result_cmd(run_id, as_json):
    """Read selected decisions and identify stale reports."""
    emit(response(ExperimentService(find_workspace_root()).result, run_id), as_json)


@click.command("resources")
@click.argument("run_id")
@click.option("--json", "as_json", is_flag=True)
def resources_cmd(run_id, as_json):
    """Show sealed runtime observations and measurement gaps."""
    emit(response(resources, find_workspace_root(), run_id), as_json)


@click.command("compare")
@click.argument("reference")
@click.argument("candidate")
@click.option("--output", required=True)
@click.option("--json", "as_json", is_flag=True)
def compare_cmd(reference, candidate, output, as_json):
    """Compare required output bytes from two verified runs."""
    emit(
        response(compare, find_workspace_root(), reference, candidate, output), as_json
    )


@click.command("archive")
@click.argument("run_id")
@click.option("--json", "as_json", is_flag=True)
def archive_cmd(run_id, as_json):
    """Copy a current run into a local content-addressed archive."""
    emit(response(export_run, find_workspace_root(), run_id), as_json)


@click.command("verify-archive")
@click.argument("archive_id")
@click.option("--json", "as_json", is_flag=True)
def verify_archive_cmd(archive_id, as_json):
    """Check manifest identity and every referenced object."""
    emit(response(verify_archive, find_workspace_root(), archive_id), as_json)


@click.command("history")
@click.option("--offset", type=int, default=0)
@click.option("--limit", type=int, default=20)
@click.option("--json", "as_json", is_flag=True)
def history_cmd(offset, limit, as_json):
    """Read proposed hypotheses, recorded interpretations and run references."""

    def history():
        report = ExperimentService(find_workspace_root()).history(offset, limit)
        report["runs"]["items"] = [
            {
                key: row[key]
                for key in (
                    "run_id",
                    "experiment_id",
                    "state",
                    "contract_hash",
                    "bundle_id",
                )
            }
            for row in report["runs"]["items"]
        ]
        return report

    emit(response(history), as_json)


@click.command("prior")
@click.option("--experiment")
@click.option("--family")
@click.option("--offset", type=int, default=0)
@click.option("--limit", type=int, default=20)
@click.option("--json", "as_json", is_flag=True)
def prior_cmd(experiment, family, offset, limit, as_json):
    """Retrieve previous outcomes, including negatives and exact design matches."""
    emit(
        response(
            ExperimentService(find_workspace_root()).prior,
            experiment,
            family,
            offset,
            limit,
        ),
        as_json,
    )


@click.group("campaign")
def campaign_cmd():
    """Prepare, register and continue a local research campaign."""


@campaign_cmd.command("prepare")
@click.argument("plan", type=click.Path(path_type=Path, exists=True))
@click.option("--json", "as_json", is_flag=True)
def prepare(plan, as_json):
    """Resolve experiment identities without committing the plan."""
    emit(
        response(
            lambda: Campaign(find_workspace_root()).prepare(
                strict_json(plan.read_bytes())
            )
        ),
        as_json,
    )


@campaign_cmd.command("register")
@click.argument("plan", type=click.Path(path_type=Path, exists=True))
@click.option("--expect", required=True)
@click.option("--json", "as_json", is_flag=True)
def register(plan, expect, as_json):
    """Register exactly the reviewed plan ID."""
    emit(
        response(
            lambda: Campaign(find_workspace_root()).register(
                strict_json(plan.read_bytes()), expect
            )
        ),
        as_json,
    )


@campaign_cmd.command("inspect")
@click.argument("campaign_id")
@click.option("--json", "as_json", is_flag=True)
def inspect(campaign_id, as_json):
    """Reconstruct eligibility from the frozen plan and current sealed decisions."""
    emit(response(Campaign(find_workspace_root()).inspect, campaign_id), as_json)


@campaign_cmd.command("checkpoint")
@click.argument("campaign_id")
@click.option("--json", "as_json", is_flag=True)
def checkpoint(campaign_id, as_json):
    """Save a content-addressed brief without changing any decision."""
    emit(response(Campaign(find_workspace_root()).checkpoint, campaign_id), as_json)


@campaign_cmd.command("run")
@click.argument("campaign_id")
@click.argument("arm")
@click.option("--json", "as_json", is_flag=True)
def run(campaign_id, arm, as_json):
    """Run a single eligible local arm once. Fetch, verify and adjudicate separately."""
    emit(response(Campaign(find_workspace_root()).run, campaign_id, arm), as_json)


COMMANDS = (
    demo_cmd,
    stop_cmd,
    verifier_cmd,
    review_cmd,
    result_cmd,
    resources_cmd,
    compare_cmd,
    archive_cmd,
    verify_archive_cmd,
    history_cmd,
    prior_cmd,
    campaign_cmd,
)
