# EXPCON

**An open-source experiment control and verification layer for autonomous AI research.**

[![Candidate v0.3.0-rc.1](https://img.shields.io/badge/candidate-v0.3.0--rc.1-176b65)](RELEASE_NOTES.md)
[![CI on main](https://img.shields.io/github/actions/workflow/status/Gramathon/expcon/ci.yml?branch=main&label=CI%20on%20main)](https://github.com/Gramathon/expcon/actions/workflows/ci.yml?query=branch%3Amain)
[![Tested on Python 3.10 to 3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-315a86)](RELEASE_READINESS.md)
[![MCP over stdio](https://img.shields.io/badge/MCP-stdio-526276)](docs/agent-integrations/README.md)
[![MIT license](https://img.shields.io/badge/license-MIT-526276)](LICENSE)

Before an agent runs an experiment, you freeze the question and the rule for accepting an answer. EXPCON checks the files that come back and lets independent programs test the claim.

In the demo, the direct route from 0 to 5 costs 15. The [planner](src/expcon/resources/examples/routes/producer.py) says it can get there for 2.

![Shortcut from 0 through 1 to 5. The first hop costs 2. There is no edge from 1 to 5.](docs/images/shortcut.svg)
![Detour from 0 through 2, 3 and 4 to 5. The four hops cost 1, 2, 2 and 2.](docs/images/detour.svg)

The run succeeds and the log faithfully records a saving of **13**. The planner has counted a missing edge from 1 to 5 as free. Two independent checkers reject that shortcut. Both agree the detour costs 7 and saves **8**.

## Run the demo

Run these three lines from the root of this checkout on Linux with [uv](https://docs.astral.sh/uv/). For a wheel, follow the [installation guide](docs/INSTALLATION.md). The [package on PyPI](https://pypi.org/project/expcon/) is an unrelated expression converter.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv run --locked --python 3.12 --no-dev expcon demo --workspace "$scratch/routes"
```

A script proposes the routes. EXPCON freezes each contract, runs the experiment on your CPU and checks the result. The demo took [4.58 seconds after installation](docs/validation/README.md#how-long-the-demo-took) on one Linux host. No model, API key or GPU required.

<picture>
  <source media="(max-width: 610px)" srcset="docs/images/demo-compact.png">
  <img src="docs/images/demo.png" alt="Both runs complete and pass integrity checks. The checkers reject the missing hop and quarantine the claim. Both accept the detour with a saving of 8.">
</picture>

[Recorded output](docs/validation/demo-output.txt), excerpted and coloured for readability. Run IDs vary.

<details>
<summary>Inspect both runs and reproduce the verdicts</summary>

Run these in the same shell. The last command uses only the Python standard library.

```bash
controller="$UV_PROJECT_ENVIRONMENT/bin/expcon"
(cd "$scratch/routes" && "$controller" history --json && "$controller" prior --json)
python3 -I tools/validation/reproduce_demo.py "$scratch/routes"
```

The [replay](tools/validation/reproduce_demo.py) finds no valid saving for the shortcut. The detour costs 1 + 2 + 2 + 2 = 7. Its saving of **8** is optimal. [Expected results](docs/validation/demo-replay.json) · [Reproduction guide](docs/validation/README.md)

</details>

## How a claim earns support

Both runs say `VERIFIED` because the files match the run records. To earn `SUPPORTED`, a route also has to be legal, cheaper than 15 and optimal.

[One checker](src/expcon/resources/examples/routes/enumerate_paths.py) lists all possible paths. [The other](src/expcon/resources/examples/routes/relax.py) computes shortest distances from the edge costs. Neither uses the planner's estimate.

<picture>
  <source media="(max-width: 610px)" srcset="docs/images/review-compact.svg">
  <img src="docs/images/review.svg" alt="After integrity verification, rejection or disagreement leaves a claim inconclusive. If the checkers agree, the frozen rule determines whether the claim is supported or not supported.">
</picture>

[Schema 2](docs/verification/README.md) applies the rule to the checkers' measurements. A valid route that misses the target gets `NOT_SUPPORTED`. A rejected route stays `INCONCLUSIVE`. Schema 1 still uses the producer's measurements. Reproducibility requires a [separate comparison](docs/compute-backends/README.md#compare-two-runs).

**Use a trusted host.** EXPCON runs code with local permissions. Review your checkers and protect the evidence store and holdout data. [Architecture](docs/architecture/README.md) · [Trust model](TRUST_MODEL.md) · [Limitations](docs/limitations/README.md)

## Pick up a campaign

Our audit covered [3,136 run records](SANTA_RESEARCH_LESSONS.md) from the [Santa 2026 campaign](SANTA_CASE_STUDY.md). One search passed its test with zero legal outcomes. The rule only checked whether the report was internally consistent.

When another agent takes over, it can recover the rule, the evidence and the reason to continue from the workspace.

* `expcon prior --json` retrieves previous attempts, including negative and quarantined results.
* `expcon campaign inspect ID --json` shows eligible experiments and the remaining budget. A [campaign](docs/campaigns/README.md) blocks repeated designs unless you declare a replication.
* Set `execution.max_runtime_seconds` before freeze to share one time limit across local stages. Request an early stop with `expcon stop RUN_ID --json` and confirm it with `expcon status RUN_ID --json`. [Runtime controls](docs/compute-backends/README.md)

## Connect an agent

Use the CLI directly or add MCP to the demo environment. Configure your client to launch the second command with absolute paths.

```bash
uv sync --locked --python 3.12 --no-dev --extra mcp
"$UV_PROJECT_ENVIRONMENT/bin/expcon-mcp" --stdio --workspace "$scratch/routes"
```

Start with `expcon_doctor`, `research_prior` and `experiment_inspect`. Agents can propose hypotheses and request runs. No MCP tool lets an agent install a trusted checker or set a verdict. [Codex, Claude Code, Pi and other clients](docs/agent-integrations/README.md)

## What the benchmark showed

Each controller saw the same five proposals on each of twelve synthetic graphs. The first proposal used a missing edge. After a restart, the proposer tried the same route again. We counted false claims accepted and repeat evaluations across all graphs.

| Policy | False claims accepted | Repeats | Mean s/graph |
|---|---:|---:|---:|
| No persistent log | 24 | 12 | 0.46 |
| JSONL log with retrieval | 12 | 0 | 0.44 |
| EXPCON with checks | 0 | 12 | 9.47 |
| EXPCON campaign with repeat filtering | 0 | 0 | 9.52 |

All four found the same **13 distinct valid improvements**. Logging matched the campaign on recovery and duplicate avoidance. Independent checking caught the false claims at a cost of about nine extra seconds per graph on this host. The proposer followed a script, so the study measures controller behaviour. It tells us little about how a model would adapt.

[Protocol](VALIDATION_CAMPAIGN.md) · [Results and uncertainty](VALIDATION_REPORT.md) · [Replay the study](docs/validation/benchmark.md)

In an optional [Rattle/AnTT experiment](docs/validation/antt.md), both `7 + 8 = 15` and `7 + 9 = 16` passed the proof checkers under the same theorem name. Only the first matched the registered claim. The proof covers the arithmetic alone.

## Release and documentation

This checkout is **v0.3.0-rc.1** for local Linux evaluation. The [published v0.2.0 release](https://github.com/Gramathon/expcon/releases/tag/v0.2.0) is the compatibility baseline.

* [Release notes](RELEASE_NOTES.md) · [Readiness](RELEASE_READINESS.md) · [Migration and rollback](MIGRATION_GUIDE.md)
* [Documentation](docs/README.md) · [Technical report](EXPCON_TECHNICAL_REPORT.md) · [Related work](RELATED_WORK.md)
* [Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Citation](CITATION.cff) · [MIT license](LICENSE)
