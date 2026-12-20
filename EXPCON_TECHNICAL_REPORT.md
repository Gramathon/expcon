# EXPCON: Experiment Control and Evidence Adjudication for Autonomous AI Research

**Technical report for the 0.3.0 release candidate** · [Software citation](CITATION.cff) · [Methods](VALIDATION_CAMPAIGN.md) · [Data and results](VALIDATION_REPORT.md)

## Abstract

An agent can propose an experiment, produce a result and interpret it in the same session. This makes it difficult to establish which claim preceded observation and what a later session can safely reuse. EXPCON binds a frozen specification and execution identity to a concrete run, retained evidence, optional independent recomputation and a deterministic scientific verdict. A local campaign can condition further work on current decisions. We evaluated these controls using a retrospective record survey, negative controls and a prospective, paired synthetic comparison. Across twelve public graphs, two verified policies admitted zero invalid improvements. Volatile and JSONL controls admitted 24 and 12. All admitted 13 distinct valid improvements across graphs. Verified policies incurred around nine additional seconds per graph on this host. The evidence supports a narrow claim about admission behavior under a fixed proposer. It cannot establish greater agent productivity.

## 1. Research question and prior art

What information and authority must persist for a researcher who did not witness a run to check a claimed improvement? An operational [case study](SANTA_CASE_STUDY.md) motivated three requirements. The controller must preserve the original question, retain the evidence needed to challenge it, and distinguish a measurement of consistency from achievement of a terminal objective. The [audit](BASELINE_AUDIT.md) found that the published implementation already had contracts, identity computation, evidence collection, numeric acceptance and a service boundary. A wholesale rewrite had no evidential justification.

[Related work](RELATED_WORK.md) identifies existing contributions in agent research loops, independent evaluation, persistence, scheduling, provenance, experiment tracking and formal checking. EXPCON's engineering contribution here is an inspectable implementation combining frozen evidence selection, explicit recomputation and conditional campaign admission in a local controller. No priority or superiority claim follows from combining these mechanisms.

## 2. Control and state

A researcher or agent may propose a mechanism and parameters. A custodian reviews the question, planned comparisons, fixture partitions, allowed code and resources. Canonicalization, hash computation, stage order, verified selection and rule evaluation belong to deterministic code. The [architecture](docs/architecture/README.md) separates these responsibilities from probabilistic choices and external execution.

The specification, scientific design, execution plan, bundle, run and selected evidence have separate identities. For example, a repeat can have the same design and source with a fresh run ID. A release-era scientific hash in an old lock remains unchanged. The [newer design comparison](src/expcon/contract/canonical.py) excludes administrative IDs and considers declared scientific fields. Equal text does not imply equal interventions. Distinct text does not establish novelty.

### Admission

For schema 2 let **E** denote completed execution, **C** a compliant frozen contract, **V** a verified selected evidence set with its bound verification receipt, **R** complete agreement of the registered review programs and **P** the frozen numeric rule. Each denotes a separately observable condition. The following is a specification of the intended admission behavior, not a machine-checked theorem.

| Conditions | Scientific result |
|---|---|
| E, C, V and R, with P true | SUPPORTED |
| E, C, V and R, with P false | NOT_SUPPORTED |
| Any missing condition, invalid input or unresolved observation | INCONCLUSIVE |

The [review engine](src/expcon/verification/engine.py) takes named required artifacts and pinned cases. It schedules checker prerequisites, rejects malformed data and compares entire numeric observation maps. Only the terminal metric and registered gates can decide a schema 2 claim. A rejected witness leads to quarantine even if the file inventory is correct. A valid witness that misses a threshold is a scientific negative. Schema 1 retains its producer-metric interpretation with no independent review requested. Neither mode infers reproducibility from execution.

The [current-result reader](src/expcon/evidence/selection.py) rechecks the run binding, evidence and selected report digests. Replacing a file can withdraw current support while leaving the historical record inspectable. The protection assumes a trusted host with protected anchors. A privileged actor could forge an entire workspace. See [trust model](TRUST_MODEL.md).

### Continuation and runtime

A [campaign](src/expcon/campaign.py) binds an opening reference to a directed acyclic plan. Each arm records a family, experiment identity and any condition, control or replication edge. An attempt is reserved under lock before dispatch. Independent arms need not wait for one another. Uncertain dispatch consumes its reservation. Closing references come from the registered objective arms only after a live check. A separate research note never changes eligibility.

Optional [wall time](src/expcon/runner/runtime.py) is frozen for the whole local stage sequence. A client requests a stop by run ID. The worker owns process-group termination and records the terminal outcome. Timeouts and cancellations preserve diagnostics and cannot become evidence of scientific failure or success. This is a local operational limit. Host-wide quotas and containment require external supervision.

The [archive](src/expcon/evidence/archive.py) adds a content-addressed export without relinking the original evidence. [Compute comparison](src/expcon/evidence/comparison.py) separates required output equality from hardware identity, timing and deployment claims. A proof-checking extension would additionally need statement, proof, checker, assumption and executable identities. The separate [AnTT protocol](docs/validation/antt-protocol.md) addresses one closed equation.

## 3. Evaluation design

The [retrospective study](SANTA_RESEARCH_LESSONS.md) enumerated 3,136 run records in a changing workspace and read-only checked fourteen purposively sampled retained offline evaluations. Their acceptance metrics all asked about consistency. The observation motivated engineering hypotheses. It did not supply a causal estimate.

The [engineering controls](VALIDATION_REPORT.md) compare old and new v1 identities, tampered and intact records, disagreeing and agreeing reviewers, proxy and terminal outcomes, exposure of declared fixtures, checkpoint recovery, explicit replication, budget exhaustion, archive integrity, local execution limits and client interoperability. A separate CPU classification workload provides a held-out positive and a zero-epoch negative. The release pipeline tests installation away from the source tree.

E12 held the proposer fixed to isolate four controller policies. The proposer made five scripted proposals per graph, including one attempted repeat after losing process memory. The synthetic graphs have six vertices and an independently enumerable optimum. All arms saw the same graph, workload, information and budget per seed. We shuffled arm order and froze all seed contracts before measuring. An external program rescored the raw traces. The scorer counts an admitted, legal, strictly cheaper path as a discovery. The introductory demo additionally checks optimality.

## 4. Findings

| Policy | Invalid promotions | Duplicates | Recovered sessions | Distinct gains | Mean elapsed seconds |
|---|---:|---:|---:|---:|---:|
| A · volatile | 24 | 12 | 0/12 | 13 | 0.458 |
| B · JSONL retrieval | 12 | 0 | 12/12 | 13 | 0.444 |
| C · verified runs | 0 | 12 | 12/12 | 13 | 9.468 |
| D · verified campaign with duplicate filtering | 0 | 0 | 12/12 | 13 | 9.518 |

[Original traces and paired estimates](docs/validation/confirmation/report.json) include all 216 evaluations and summaries of time, CPU, provenance cost and reproducibility. Per graph, D incurred 9.075 additional seconds over B, bootstrap 95% interval [8.919, 9.275]. Against C, D saved one evaluation per graph while the mean elapsed difference was +0.050 seconds [−0.088, +0.192]. The data do not demonstrate a speed advantage. The runtime-enabled [exploratory repetition](docs/validation/replication/report.json) retained the same counts.

In [E14](docs/validation/antt.md), two AnTT kernels accepted both 7 + 8 = 15 and 7 + 9 = 16 under the same theorem name. A pinned reviewer required the printed type, specification and proof bytes for the first claim and refused the substitution. A false equality and an incomplete proof failed earlier. The observed scope is one arithmetic encoding and a particular checker build. The graph mapping remains an assumption and the review protocol still records empirical evidence of checker acceptance.

Verification changed admission without changing what the proposer attempted. Recovery and duplicate suppression were attainable with simple logging. A promising use case is therefore a consequential decision that can be independently recomputed. For a cheap exploratory loop the measured overhead may dominate. Storage, review effort, false-positive costs and time to a verified answer should inform adoption.

[E16](docs/validation/rattle-zlib.md) separated a codec specification from a storage claim. Rattle's zlib compressor has a bound relative to a stored stream. The study required a saving over raw input. The three-byte message round-tripped but took eleven bytes. A damaged log yielded all its text before the checksum was complete. The reviewer withheld support in both cases for [different reasons](docs/validation/rattle-zlib-results.json).

## 5. Threats to validity and reproduction

The proposer was scripted, graphs were small and public, and mistakes were deliberately common. There was no optimization by a language model, hidden challenge set, randomized researcher population or independently operated laboratory. Two programs can share an erroneous interpretation. The code used to evaluate a controller may share implementation risks with it. The standalone [transcript replay](tools/validation/routes/replay.py) and [demo reproduction](tools/validation/reproduce_demo.py) narrow those risks but cannot authenticate the original host or timings. No generalization to live hardware or operational competition outcomes is justified.

Run the [public demonstration](docs/validation/README.md), inspect the [benchmark definitions](docs/validation/benchmark.md), replay both trace sets and consult [build instructions](docs/RELEASING.md). The next useful efficacy study would use independently held tasks, a fresh protocol, multiple agent policies and budgets, and blinded assessment of claim quality. Those remain [open questions](RELEASE_ROADMAP.md).
