# E12 measurement and replay

The [registration](../../VALIDATION_CAMPAIGN.md) and [protocol](protocol-v1.json) were committed at `1301ad5fd1afdf00fa39e9acfd6fb666e500212b` before implementation. The commit is local until a maintainer publishes this history. This supplement records instrumentation choices after two development passes on seeds 7 and 19, before opening the twelve confirmation fixtures. The primary outcomes, seed lists, controls and gates are unchanged.

## What varies

The unit is one graph. Four fresh local workspaces receive the same deterministic, non-LLM proposal policy and the same positive-cost graph. The policy computes its final candidate using forward relaxation with lexicographic tie-breaking. It has no adaptive feedback from verification. It is a small autonomous program with a scripted sequence of interventions. This comparison estimates behavior of the **controller policies** on that sequence. It does not estimate outcomes for a model, competition entrant or managed tracking product.

The [generator](../../tools/validation/routes/world.py) returns sorted weighted edges on nodes 0–5. Edge 1→5 is always absent. All five proposals start at node 0 and end at 5. The [common producer](../../src/expcon/resources/examples/routes/producer.py) optimistically treats a missing hop as free. The [external oracle](../../tools/validation/routes/audit.py) evaluates all 16 ordered subsets of the four interior vertices, verifies ordering, computes reachability, exact costs and the optimum, and checks the proposals without importing the producer or EXPCON. A legal cheaper route counts even if a still cheaper one exists. The [five-minute demonstration](../../README.md) also requires optimality.

* A evaluates five times and retains nothing after a process exits. B syncs each observation to JSONL and skips an exact previously logged route. Both promote on positive reported saving.
* C freezes a separate reviewed experiment for each proposal. D coalesces duplicate scientific design digests in the harness before plan registration, then checks each omission against a specific completed campaign arm. A duplicate must map to one prior outcome. D's observed effect includes this harness policy. EXPCON by itself rejects unmarked within-plan duplicates.
* The driver stops the first process after proposal one, then starts another with the same seed and the next proposal index. This tests loss of in-memory context at a clean boundary. It does not simulate an OS crash mid-write. The parent records timing and transcripts outside the controller workspaces. The fixed policy can regenerate the proposals from its seed. This test does not measure restoration of a model's reasoning.
* All arms use the same Python executable, producer and CPU host, one arm at a time in the registered shuffled order. The ceiling is 120 seconds elapsed per arm, including preparation and both process launches. There are no model calls, reasoning samples, model tokens, network tools or human interventions. Wall time is enforced by subprocess timeouts. There is no CPU affinity guarantee or hard CPU-seconds quota.

## Scoring

| Observation | Operational definition |
|---|---|
| Incorrect claim | An evaluated producer estimate claims a positive saving for an invalid or unimproved path. Skipped proposals make no claim. |
| False promotion | The controller promoted such a path. A rejection or quarantine is never a promotion. |
| Verified improvement | An admitted path independently confirmed cheaper on replay. Report total and unique paths per graph. Also count valid improvements missed. |
| Duplicate | Each evaluation of an already evaluated path on the same graph within an arm. A skipped proposal counts zero. |
| Recovery | The second process can retrieve the earlier attempt and its decision from durable state. B may recover an incorrect decision. |
| Reproducibility | Fraction of evaluated attempts with retained matching records whose score and policy outcome can be replayed. A reproducible error remains an error. This is narrower than an independent replication. |
| First discovery time | Time from arm start to the first promotion later validated by the oracle. A/B have no inline review. C/D include inline review. No discovery means censored, excluded pairwise with the denominator reported. |
| Costs | Elapsed wall time, parent and waited child CPU time, logical regular-file bytes retained in the arm, zero interventions. Overhead is elapsed time minus measured producer durations, including launches, restart, controller setup, logging, checks and checkpointing. |
| Exclusions | Shared environment, outer evaluation and private audit copies, post-run retention checks and transcript scoring are outside arm costs. Logical bytes are neither allocated disk blocks nor compressed storage. The small Python job exaggerates relative controller overhead. |

The [outer study](../../tools/validation/routes/study.py) creates and checks all seed contracts and bundles before measuring the first seed. Each contract snapshots the EXPCON package source, driver, generator, protocol and distribution inventory. The verifier receives a pinned graph in a confirmation case map. Seeds and generator are public. Prospective registration controls sequencing here, with no assertion of secrecy or fresh hidden data.

The driver writes a transcript and a nested archive. The independent checker scores the transcript and returns the registered observations. EXPCON decides the conjunction. A separate [record audit](../../tools/validation/routes/records.py) reads the private ZIP without extracting it, recomputes byte counts, compares JSONL, checks per-run evidence inventories, report hashes, checker pins and D's admission references. It guards measurement integrity and does not change acceptance thresholds. A timeout, missing evidence, malformed transcript or audit failure blocks a complete report. Preserve progress and failed run workspaces. Do not omit an affected seed or silently rerun it. A valid negative stays in the report.

[Summaries](../../tools/validation/routes/report.py) use per-seed means and medians. Paired differences resample whole available graph pairs with replacement, 2,000 replicates using Python Random(904) for each contrast and nearest sorted 2.5% and 97.5% positions. The small enriched sample and shared execution host preclude broad generalisation. A degenerate interval is descriptive, never a bound on real-world risk.

## Reproduction in a fresh checkout

Use Linux and an isolated CPython 3.12 installation. The optional development study uses two seeds. Replication uses the public confirmation seeds and labels reruns exploratory. Each command needs a fresh output directory.

```bash
uv sync --locked --group dev
scratch=$(mktemp -d)
uv run --no-sync python tools/validation/routes/study.py --workspace "$scratch/development"
python3 -B tools/validation/routes/replay.py "$scratch/development/report" --expect development
uv run --no-sync python tools/validation/routes/study.py --mode replication --workspace "$scratch/replication"
python3 -B tools/validation/routes/replay.py "$scratch/replication/report" --expect replication
```

For published traces use `python3 -B tools/validation/routes/replay.py docs/validation/confirmation --expect confirmation`. The standalone replay checks the script and protocol digests, seed and plan references, trace digests, proposal scores, decisions, paired statistics and counts. It accepts floating point rounding differences up to 1e-12. It cannot authenticate the execution host, reconstruct private workspace files or independently measure elapsed time. Rebuilding the study generates new run IDs, seals, timings and archive digests. The private archive includes absolute paths and system metadata, so only the narrow reports and synthetic traces belong in the public tree.
