"""Official MCP SDK transports for the explicit-workspace controller."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from expcon import __version__
from mcp.server.transport_security import TransportSecuritySettings

from expcon.service.controller import ExperimentService, page
from expcon.bundle.bundle import BundleVerifier
from expcon.contract.operations import diff_experiment
from expcon.adjudication.adjudication import Adjudicator
from expcon.campaign import Campaign
from expcon.contract.contract import _load_schema
from expcon.evidence.comparison import compare, resources
from expcon.service.protocol import CAPABILITIES, response


def create_server(workspace_root: str, port: int = 7680) -> FastMCP:
    service = ExperimentService(workspace_root)
    campaigns = Campaign(service.root)
    mcp = FastMCP(
        "expcon",
        host="127.0.0.1",
        port=port,
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=["127.0.0.1:*", "localhost:*", "testserver"],
            allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
        ),
    )

    @mcp.tool()
    def expcon_doctor() -> dict[str, Any]:
        """Discover installed capability; this is a trusted-host controller."""
        from expcon.backends.kaggle import KaggleApiTransport, KaggleCliTransport

        return {
            "version": __version__,
            "protocol": CAPABILITIES,
            "trust_model": "trusted-host",
            "workspace": str(service.root),
            "kaggle": {
                "api": KaggleApiTransport().capabilities(),
                "cli": KaggleCliTransport().capabilities(),
            },
        }

    @mcp.tool()
    def experiment_list(offset: int = 0, limit: int = 50) -> dict[str, Any]:
        """List editable and retained experiment references."""
        return page(
            [
                str(p.parent.relative_to(service.root))
                for p in sorted(
                    (service.root / "experiments").glob("*/EXPERIMENT.yaml")
                )
            ],
            offset,
            limit,
        )

    @mcp.tool()
    def experiment_init(experiment: str, contract: dict) -> dict[str, Any]:
        """Create a new v3 editable draft; never replace an existing version."""
        return response(service.init, experiment, contract)

    @mcp.tool()
    def experiment_inspect(experiment: str) -> dict[str, Any]:
        """Read contract and authoritative lifecycle and frozen identity."""
        return response(service.inspect, experiment)

    @mcp.tool()
    def experiment_validate(experiment: str) -> dict[str, Any]:
        """Validate the experiment structurally without executing science."""
        return response(service.validate, experiment)

    @mcp.tool()
    def experiment_preflight(
        experiment: str, inputs: dict[str, str] | None = None
    ) -> dict[str, Any]:
        """Compute the candidate identity to review before explicit freeze."""
        return response(service.preflight, experiment, inputs)

    @mcp.tool()
    def experiment_freeze(
        experiment: str, expected_candidate_id: str
    ) -> dict[str, Any]:
        """Freeze the reviewed candidate; edits require another preflight."""
        return response(service.freeze, experiment, expected_candidate_id)

    @mcp.tool()
    def experiment_submit(
        draft_directory: str, expected_candidate_id: str | None = None
    ) -> dict[str, Any]:
        """Deprecated admission-only import and freeze. Does not execute a run."""
        return response(service.import_draft, draft_directory, expected_candidate_id)

    @mcp.tool()
    def experiment_diff(experiment: str) -> dict[str, Any]:
        """Detect drift from retained frozen identity."""

        def checked_diff():
            service.validate(experiment)
            return diff_experiment(service.experiment(experiment))

        return response(checked_diff)

    @mcp.tool()
    def experiment_bundle(experiment: str) -> dict[str, Any]:
        """Materialize and verify a clean frozen experiment bundle."""
        return response(service.bundle, experiment)

    @mcp.tool()
    def bundle_verify(bundle: str, expected_bundle_id: str) -> dict[str, Any]:
        """Verify bundle bytes against an independently retained identity."""
        return response(
            lambda: BundleVerifier(service.path(bundle), expected_bundle_id).verify()
        )

    @mcp.tool()
    def experiment_run(
        experiment: str,
        idempotency_key: str,
        backend: str = "local",
        kernel: str | None = None,
        inputs: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Explicitly execute a frozen bundle. Returns a durable run ID promptly."""
        return response(
            service.run, experiment, idempotency_key, backend, kernel, inputs
        )

    @mcp.tool()
    def experiment_status(run_id: str) -> dict[str, Any]:
        """Reconcile persisted execution with backend observation."""
        return response(service.status, run_id)

    @mcp.tool()
    def experiment_stop(run_id: str) -> dict[str, Any]:
        """Request a local stop. Check experiment_status for the confirmed runtime outcome."""
        return response(service.stop, run_id)

    @mcp.tool()
    def experiment_events(
        run_id: str, offset: int = 0, limit: int = 50
    ) -> dict[str, Any]:
        """Read a bounded page from the durable event ledger."""
        return response(
            lambda: page(service.lifecycle.get_run_events(run_id), offset, limit)
        )

    @mcp.tool()
    def experiment_fetch(run_id: str) -> dict[str, Any]:
        """Collect immutable evidence from an observed completed run."""
        return response(service.fetch, run_id)

    @mcp.tool()
    def experiment_verify(run_id: str) -> dict[str, Any]:
        """Verify evidence against retained run, bundle, and seals."""
        return response(service.verify, run_id)

    @mcp.tool()
    def experiment_adjudicate(run_id: str) -> dict[str, Any]:
        """Evaluate independent execution, contract, evidence, and scientific statuses."""
        return response(service.adjudicate, run_id)

    @mcp.tool()
    def experiment_result(run_id: str) -> dict[str, Any]:
        """Read selected verification and adjudication; never runs lifecycle steps."""
        return response(service.result, run_id)

    @mcp.tool()
    def experiment_artifacts(
        run_id: str, offset: int = 0, limit: int = 50
    ) -> dict[str, Any]:
        """List registered artifacts and provenance."""
        return response(service.artifacts, run_id, offset, limit)

    @mcp.tool()
    def artifact_read(
        run_id: str, artifact_id: str, offset: int = 0, limit: int = 8192
    ) -> dict[str, Any]:
        """Read a bounded range of a checksum-verified registered artifact."""
        return response(service.artifact_read, run_id, artifact_id, offset, limit)

    @mcp.tool()
    def research_history(offset: int = 0, limit: int = 50) -> dict[str, Any]:
        """Recover proposals, runs, and decisions from persistent state."""
        return response(service.history, offset, limit)

    @mcp.tool()
    def research_propose(
        hypothesis: str, details: dict | None = None
    ) -> dict[str, Any]:
        """Append a research proposal; a proposal does not authorize execution."""
        if not hypothesis.strip():
            raise ValueError("HYPOTHESIS_REQUIRED")
        return response(
            service.record, "proposals", {**(details or {}), "hypothesis": hypothesis}
        )

    @mcp.tool()
    def research_record_decision(
        interpretation: str, referenced_runs: list[str], details: dict | None = None
    ) -> dict[str, Any]:
        """Append interpretation with validated run references; never changes verdicts."""
        return response(
            service.record,
            "decisions",
            {
                **(details or {}),
                "interpretation": interpretation,
                "referenced_runs": referenced_runs,
            },
        )

    @mcp.tool()
    def expcon_schema(name: str) -> dict[str, Any]:
        """Read a packaged schema. Choose experiment-v1, experiment-v2 or campaign-v1."""
        if name not in {"experiment-v1", "experiment-v2", "campaign-v1"}:
            return {
                "status": "BLOCKED",
                "code": "UNKNOWN_SCHEMA",
                "hint": "Use expcon_doctor for supported versions.",
            }
        return _load_schema(name + ".json")

    @mcp.tool()
    def experiment_review(run_id: str) -> dict[str, Any]:
        """Run operator-provisioned independent checks on verified evidence or read the retained review."""
        return response(Adjudicator(service.root).independent_review, run_id)

    @mcp.tool()
    def experiment_resources(run_id: str) -> dict[str, Any]:
        """Read sealed resource observations. Unknown physical and performance claims stay separate."""
        return response(resources, service.root, run_id)

    @mcp.tool()
    def experiment_compare(
        reference: str, candidate: str, output: str
    ) -> dict[str, Any]:
        """Compare one required artifact from two verified runs and report design and runtime identities."""
        return response(compare, service.root, reference, candidate, output)

    @mcp.tool()
    def research_prior(
        experiment: str | None = None,
        family: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Retrieve outcomes by exact design, declared relationship or family, including negative results."""
        return response(service.prior, experiment, family, offset, limit)

    @mcp.tool()
    def campaign_prepare(plan: dict) -> dict[str, Any]:
        """Resolve a campaign-v1 plan of frozen local arms. Review the returned plan_id."""
        return response(campaigns.prepare, plan)

    @mcp.tool()
    def campaign_register(plan: dict, expected_plan_id: str) -> dict[str, Any]:
        """Register a reviewed plan once. No run is started."""
        return response(campaigns.register, plan, expected_plan_id)

    @mcp.tool()
    def campaign_inspect(campaign_id: str) -> dict[str, Any]:
        """Recover live decision, admissible arms, run IDs, budget and frozen criteria."""
        return response(campaigns.inspect, campaign_id)

    @mcp.tool()
    def campaign_checkpoint(campaign_id: str) -> dict[str, Any]:
        """Persist an immutable brief. Always re-inspect before continuation."""
        return response(campaigns.checkpoint, campaign_id)

    @mcp.tool()
    async def campaign_run(campaign_id: str, arm: str) -> dict[str, Any]:
        """Reserve one eligible arm and await local execution. Fetch, verify and adjudicate separately."""
        import asyncio

        return await asyncio.to_thread(response, campaigns.run, campaign_id, arm)

    return mcp


def create_app(workspace_root: str | None = None):
    return create_server(
        workspace_root or os.environ.get("EXPCON_WORKSPACE", str(Path.cwd()))
    ).streamable_http_app()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workspace", default=os.environ.get("EXPCON_WORKSPACE", str(Path.cwd()))
    )
    parser.add_argument("--stdio", action="store_true")
    parser.add_argument("--port", type=int, default=7680)
    parser.add_argument(
        "--host", default="127.0.0.1", choices=["127.0.0.1", "localhost"]
    )
    args = parser.parse_args()
    create_server(args.workspace, args.port).run(
        transport="stdio" if args.stdio else "streamable-http"
    )


if __name__ == "__main__":
    main()
