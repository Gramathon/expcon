# EXPCON

**An open-source experiment control and verification layer for autonomous AI research.**

[![Candidate v0.3.0-rc.1](https://img.shields.io/badge/candidate-v0.3.0--rc.1-176b65)](RELEASE_NOTES.md)
[![CI on main](https://img.shields.io/github/actions/workflow/status/Gramathon/expcon/ci.yml?branch=main&label=CI%20on%20main)](https://github.com/Gramathon/expcon/actions/workflows/ci.yml?query=branch%3Amain)
[![Tested on Python 3.10 to 3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-315a86)](RELEASE_READINESS.md)
[![MCP over stdio](https://img.shields.io/badge/MCP-stdio-526276)](docs/agent-integrations/README.md)
[![MIT license](https://img.shields.io/badge/license-MIT-526276)](LICENSE)

An agent reports that a solver runs twice as fast. The log confirms the time. What if the solver just stopped early?

With EXPCON, you can require a shorter runtime **and** an error below 0.01. You freeze that rule before the run. A separate program can check the answer, and EXPCON keeps the evidence behind the verdict.

[Run the demo](#run-the-demo) · [Connect an agent](#connect-an-agent) · [Install](docs/INSTALLATION.md) · [Docs](docs/README.md)

## What can you research with EXPCON?

You can test one computational hypothesis or compare several in a campaign. You supply the code, data and checks for your field. An **experiment contract** specifies what to run, which outputs to keep and what would count as support.

<picture>
  <source media="(max-width: 610px)" srcset="docs/images/research-compact.svg">
  <img src="docs/images/research.svg" alt="Machine learning, algorithms, simulation and hardware studies follow the same cycle. Propose a hypothesis, freeze the contract, run the experiment, verify the evidence, check the claim and record the verdict. The record informs the next hypothesis.">
</picture>

<details>
<summary>Five example hypotheses and how to test them</summary>

| Hypothesis | What to check |
|---|---|
| A **smaller model** retains accuracy. | Compare model sizes and score both on the same held-out cases. |
| A **scheduling algorithm** finishes all jobs sooner. | Check job dependencies and recompute the finish time of the last job. |
| A **simulation** runs faster at the same accuracy. | Compare runtimes and measure error against a reference solution. |
| An **FPGA** reduces the time per batch. | Match the reference outputs and time the whole batch, including transfers. |
| A checkpoint helps an **AI agent** recover after a restart. | Interrupt matched runs and count how often the agent resumes the right task. |

When you [design a study](docs/research-methodology/README.md), you choose the baseline, thresholds and verification code. A hardware study also needs [evidence from the device](docs/compute-backends/README.md#adapter-boundaries).

</details>

## Run the demo

Can a route planner beat the direct route from 0 to 5? Try it on Linux with [uv](https://docs.astral.sh/uv/) from the root of this checkout. The demo runs on your CPU without a model or API key.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv run --locked --python 3.12 --no-dev expcon demo --workspace "$scratch/routes"
```

The [scripted planner](src/expcon/resources/examples/routes/producer.py) claims it can cut the cost from 15 to 2. The run succeeds and the log records a saving of **13**.

![Shortcut from 0 through 1 to 5. The first hop costs 2. There is no edge from 1 to 5.](docs/images/shortcut.svg)
![Detour from 0 through 2, 3 and 4 to 5. The four hops cost 1, 2, 2 and 2.](docs/images/detour.svg)

There’s no edge from 1 to 5. The planner counted that hop as free. Two independent checkers reject the shortcut. The script registers the detour as a new experiment. Both checkers agree it costs 7 and saves **8**.

<picture>
  <source media="(max-width: 610px)" srcset="docs/images/demo-compact.png">
  <img src="docs/images/demo.png" alt="Both runs complete and pass integrity checks. The checkers reject the missing hop and quarantine the claim. Both accept the detour with a saving of 8.">
</picture>

[Recorded output](docs/validation/demo-output.txt), excerpted and coloured for readability. Run IDs vary. The demo took [4.58 seconds after installation](docs/validation/README.md#how-long-the-demo-took) on one Linux host.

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

### Try it with Rattle and zlib

Which would you keep, a 296-byte file or a 297-byte file? A streaming reader recovers every line of the log from both. The smaller one is missing a checksum byte. A third test shows how a valid stream can turn three bytes into eleven.

```bash
uv run --locked --python 3.12 --no-dev expcon demo rattle-zlib --workspace "$(mktemp -d)/zlib"
```

This runs three fresh experiments with **recorded Rattle streams**. Python checks the bytes and EXPCON applies the size rule. See the [output](docs/validation/rattle-zlib-output.txt) or [run the native programs and reproduce the decisions](docs/validation/rattle-zlib.md).

## How a claim earns support

Both route experiments say `VERIFIED` because the files match the run records. To earn `SUPPORTED`, a route also has to be legal, cheaper than 15 and optimal.

[One checker](src/expcon/resources/examples/routes/enumerate_paths.py) lists all possible paths. [The other](src/expcon/resources/examples/routes/relax.py) computes shortest distances from the edge costs. Neither uses the planner’s estimate.

<picture>
  <source media="(max-width: 610px)" srcset="docs/images/review-compact.svg">
  <img src="docs/images/review.svg" alt="After integrity verification, rejection or disagreement leaves a claim inconclusive. If the checkers agree, the frozen rule determines whether the claim is supported or not supported.">
</picture>

[Schema 2](docs/verification/README.md) applies the frozen numeric rule to the checkers’ measurements. A valid route that misses the target gets `NOT_SUPPORTED`. A rejected route stays `INCONCLUSIVE`. Schema 1 uses the producer’s measurements. Reproducibility requires a [separate comparison](docs/compute-backends/README.md#compare-two-runs).

**Use a trusted host.** EXPCON runs code with local permissions. Review your checkers and protect the evidence store and holdout data. [Architecture](docs/architecture/README.md) · [Trust model](TRUST_MODEL.md) · [Limitations](docs/limitations/README.md)

## Pick up a campaign

A [campaign](docs/campaigns/README.md) groups related hypotheses, controls and replications. You decide which results allow the next experiment to start and how many attempts to spend. A new agent can recover the plan and previous results from the workspace.

* `expcon prior --json` retrieves previous attempts, including negative and quarantined results.
* `expcon campaign inspect ID --json` shows eligible experiments and the remaining budget. Repeating an identical design requires an explicit replication.
* Set `execution.max_runtime_seconds` before freeze to share one time limit across local stages. Request an early stop with `expcon stop RUN_ID --json` and confirm it with `expcon status RUN_ID --json`. [Runtime controls](docs/compute-backends/README.md)

## Connect an agent

Agents can use the CLI directly or connect over MCP. To try MCP in the demo environment, run these commands in the same shell. Configure your client to launch the second command with absolute paths.

```bash
uv sync --locked --python 3.12 --no-dev --extra mcp
"$UV_PROJECT_ENVIRONMENT/bin/expcon-mcp" --stdio --workspace "$scratch/routes"
```

Start with `expcon_doctor`, `research_prior` and `experiment_inspect`. Agents can propose hypotheses and request runs. No MCP tool lets an agent install a trusted checker or set a verdict. [Codex, Claude Code, Pi and other clients](docs/agent-integrations/README.md)

## What the benchmark showed

Each controller saw the same five proposals on each of twelve synthetic graphs. The first proposal used a missing edge. After a restart, the proposer tried the same route again. We counted how many false claims each policy accepted and how many experiments it repeated. Times are per graph.

| Policy | False claims accepted | Repeats | Mean s/graph |
|---|---:|---:|---:|
| No persistent log | 24 | 12 | 0.46 |
| JSONL log with retrieval | 12 | 0 | 0.44 |
| EXPCON with checks | 0 | 12 | 9.47 |
| EXPCON campaign with repeat filtering | 0 | 0 | 9.52 |

All four found the same **13 distinct valid improvements**. Logging matched the campaign on recovery and duplicate avoidance. Independent checking caught the false claims at a cost of about nine extra seconds per graph on this host. The proposer followed a script, so the study measures controller behaviour. It tells us little about how a model would adapt.

[Protocol](VALIDATION_CAMPAIGN.md) · [Results and uncertainty](VALIDATION_REPORT.md) · [Replay the study](docs/validation/benchmark.md)

<details>
<summary>Two more examples from Santa 2026 and Rattle/AnTT</summary>

Our audit covered [3,136 run records](SANTA_RESEARCH_LESSONS.md) from the [Santa 2026 campaign](SANTA_CASE_STUDY.md). One search passed its test with zero legal outcomes. The rule only checked whether the report was internally consistent.

In a separate [Rattle/AnTT experiment](docs/validation/antt.md), both `7 + 8 = 15` and `7 + 9 = 16` passed the proof checkers under the same theorem name. Only the first matched the registered claim. The proof covers the arithmetic alone.

</details>

## How we check a release

Can a cheaper order still fail the test? Our [scientific CI](docs/validation/scientific-integrity.md) installs the wheel and runs a packing algorithm. One candidate leaves out a part. Another is too heavy to ship. A separate program enumerates every exact order and checks each verdict. A correct `NOT_SUPPORTED` result passes CI. A false promotion fails it.

## Release and installation

This checkout is **v0.3.0-rc.1** for local Linux evaluation. The [published v0.2.0 release](https://github.com/Gramathon/expcon/releases/tag/v0.2.0) is the compatibility baseline.

Follow the [installation guide](docs/INSTALLATION.md) for a verified wheel. The [package named `expcon` on PyPI](https://pypi.org/project/expcon/) is an unrelated expression converter.

* [Release notes](RELEASE_NOTES.md) · [Readiness](RELEASE_READINESS.md) · [Migration and rollback](MIGRATION_GUIDE.md)
* [Documentation](docs/README.md) · [Technical report](EXPCON_TECHNICAL_REPORT.md) · [Related work](RELATED_WORK.md)
* [Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Citation](CITATION.cff) · [MIT license](LICENSE)
