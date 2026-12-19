# EXPCON

**An open-source experiment control and verification layer for autonomous AI research.**

A research agent proposes a shortcut. Its program finishes successfully and logs a saving of 13. The shortcut uses an edge that does not exist.

A log can faithfully preserve that mistake. EXPCON freezes the question and acceptance rule before execution, checks returned files against the run record, and lets separately installed checkers recompute the result. The invalid route stays in the history. A successor that saves 8 on a legal, optimal path earns support.

[Five-minute demo](docs/validation/README.md) · [Architecture](docs/architecture/README.md) · [Agent integration](docs/agent-integrations/README.md) · [Validation](VALIDATION_REPORT.md) · [Trust model](TRUST_MODEL.md)

## Run the demo

From this candidate checkout on Linux with [uv](https://docs.astral.sh/uv/) and Python 3.12, use a fresh controller environment. No provider account, GPU or model is required.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv sync --locked --python 3.12 --no-dev
controller="$UV_PROJECT_ENVIRONMENT/bin/expcon"
"$controller" demo --workspace "$scratch/routes"
(cd "$scratch/routes" && "$controller" history --json && "$controller" prior --json)
python3 -I tools/validation/reproduce_demo.py "$scratch/routes"
```

The proposer is scripted. Both experiments actually freeze, execute, collect evidence and run two independent implementations of the route check.

| Proposal | Execution / contract / evidence | Review | Scientific verdict |
|---|---|---|---|
| Shortcut, estimated saving 13 | Completed / compliant / verified | Quarantined | Inconclusive |
| Successor, saving 8 | Completed / compliant / verified | Agreed | Supported |

The last command recomputes the route decisions using only Python's standard library. [Recorded output and reproduction instructions](docs/validation/README.md) explain what this checks.

## How a claim earns support

```mermaid
flowchart LR
  A[Agent proposes] --> C[Reviewed contract]
  C --> F[Freeze and verify bundle]
  F --> B[Execution backend]
  B --> E[Collect and verify evidence]
  E --> V[Independent checkers]
  V -->|Agreement| R[Frozen acceptance rule]
  V -->|Reject or disagree| Q[Quarantine]
  Q --> H[Research history]
  R --> H
  H --> P[Campaign decision]
```

Schema 2 uses checker observations for the terminal metric and every required gate. Proxy improvements alone cannot promote a result. Schema 1 still uses producer-reported observations and records that independent review was not requested. A negative scientific verdict is a valid outcome. Reproducibility requires a separate comparison.

**Trust boundary.** Run reviewed code on a trusted host. The controller does not isolate hostile workloads, prove checker correctness or guarantee holdout secrecy. Protect the controller, evidence seals and trusted verifier store. [Read the limits](docs/limitations/README.md) before connecting an agent.

## Connect an agent

Use the CLI directly or install the MCP extra into the same scratch environment.

```bash
uv sync --locked --python 3.12 --no-dev --extra mcp
"$UV_PROJECT_ENVIRONMENT/bin/expcon-mcp" --stdio --workspace "$scratch/routes"
```

Configure that command in the client. Start with `expcon_doctor`, `research_prior` and `experiment_inspect`. The agent may propose a hypothesis and request authorized actions. It cannot provision checkers through MCP or write a verdict through the research notes API. [Codex, Claude Code, Pi and generic MCP setup](docs/agent-integrations/README.md) includes skill installation and permission boundaries.

Local experiments can declare `execution.max_runtime_seconds` before freeze. Use `expcon run REF --detach --json` for a run ID, `expcon stop RUN_ID --json` to request termination and `expcon status RUN_ID --json` to confirm it. [Runtime and backend guide](docs/compute-backends/README.md).

## What the benchmark showed

Across twelve matched synthetic graphs, the volatile controller promoted 24 invalid claims and a JSONL baseline promoted 12. Both verified controllers promoted zero. All four admitted the same 13 distinct valid improvements across graphs. Simple logging matched the campaign on recovery and duplicate suppression. The verified arms took about 9.5 seconds per graph on this host, versus about 0.45 seconds for the simpler controls.

This is a fixed-proposer controller stress test. It provides no evidence of better model reasoning or greater discovery productivity. [Protocol](VALIDATION_CAMPAIGN.md) · [Results and uncertainty](VALIDATION_REPORT.md) · [Replay data](docs/validation/confirmation/report.json)

## Release and documentation

This checkout prepares **v0.3.0-rc.1**. The latest published GitHub release verified in the audit was [v0.2.0](https://github.com/Gramathon/expcon/releases/tag/v0.2.0). **The [PyPI name](https://pypi.org/pypi/expcon/json) belongs to an unrelated project.** Use the checkout or an exact verified wheel. [Installation](docs/INSTALLATION.md) · [Release notes](RELEASE_NOTES.md) · [Migration and rollback](MIGRATION_GUIDE.md) · [Readiness](RELEASE_READINESS.md)

* [Documentation index](docs/README.md) covers contracts, campaigns, storage, hardware and testing.
* [Technical report](EXPCON_TECHNICAL_REPORT.md), [sanitised case study](SANTA_CASE_STUDY.md) and [related work](RELATED_WORK.md) explain the motivation and scope.
* [Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Citation](CITATION.cff) · [MIT license](LICENSE)
