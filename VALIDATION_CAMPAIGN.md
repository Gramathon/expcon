# Release validation protocol · registered before implementation

[Machine-readable registration](docs/validation/protocol-v1.json) · [baseline](BASELINE_AUDIT.md) · [decision ledger](ARCHITECTURE_DECISIONS.md)

This is an internal prospective engineering registration in Git, without an external timestamp authority. Baseline checks preceded these decisions. Freeze the exact candidate and harness identities for comparisons. Keep a unique output directory, retain failures, and record amendments before confirmation. The 12 confirmation seeds are public for replication. They must stay out of development runs and CI tuning. A failed comparison remains a result. A scientific change requires a separately authorized successor. A post-failure repair cannot turn the same confirmation set into fresh evidence.

## Falsification conditions

| ID | Prediction and controlled comparison | Failure criterion |
|---|---|---|
| E01 | Existing v1 identities, locks, CLI and positive/negative CPU outcomes survive. Compare a fixture produced by the released wheel with the candidate and exercise Python 3.10–3.12. | Identity drift, rewritten historical file or regression in an offline release gate. |
| E02 | Clean evidence verifies. Mutating a sealed file or selected decision, dropping a seal, premature adjudication or a replacement fetch cannot yield current support. | Any false promotion, replacement through supported paths or missing negative control. |
| E03 | Separately pinned checkers agree on a legal witness. Disagreement, changed bytes, missing dependency, failure, timeout or malformed response closes admission. | Ambiguity becomes support or an unprovisioned checker executes. |
| E04 | A newly constructed controller recovers the registered hypothesis, constraints, run IDs, negative outcomes and next action after interruption. | Chat state or duplicate dispatch required to recover a recorded attempt. |
| E05 | Relabeling the same design is flagged. A changed intervention is distinguishable. A declared replication can run. | A silent duplicate passes the campaign gate or a legitimate replication is impossible. |
| E06 | Hold a favorable proxy fixed and vary terminal validity and saving. Legal but unhelpful is negative. Illegal is quarantined. | A proxy, forged verdict or missing terminal value alone supports a claim. |
| E07 | Distinct development and confirmation fixtures pass. Same case ID, identical content, corrupt pin and exposed declared confirmation input fail. | Admitted overlap within the declared boundary. No claim about external leakage. |
| E08 | A preregistered graph releases the correct follow-up on a verified negative, preserves parallel controls, blocks unmet prerequisites and stops at budget or objective. | An ineligible run is scheduled by the campaign or unverified result promoted. |
| E09 | Archive repeated verified payloads twice. Check manifest and object hashes, new bytes and unchanged source. | Second pass adds payload bytes for identical content, corrupt blobs pass or original evidence changes. |
| E10 | Compare reference and replay, then a changed output. Retain identity, costs and unknown hardware claims separately. | Different bytes considered equivalent, or parity, allocation or labels imply physical execution or speedup. |
| E11 | Retain previous tool input signatures, exercise new controls, installed stdio MCP, HTTP boundary and packaged Pi client. | A transport bypasses controller gates, or a supported client cannot recover state. |
| E12 | C and D prevent invalid promotions in a paired synthetic stress test. D recovers and avoids duplicate executions. B may match D on recovery and duplicate suppression. | Any false promotion in C/D, missed D recovery or duplicate execution in D. No speed or discovery superiority is assumed. |

Evaluate E01–E11 through checks on disposable workspaces, actual EXPCON runs where applicable and clean-install workflows. Use EXPCON itself to freeze, execute, fetch, verify and adjudicate the E12 comparisons. Keep the independent checker outside the producer. Build and package checks remain external to the software being built.

## E12 design

This measures **controllers under a fixed programmatic agent**, with zero LLM calls, tokens, reasoning samples, provider tools or human steering per arm. It does not estimate a language model effect. Each paired seed defines a positive-weight, six-node directed acyclic graph, with a chain, a direct baseline, a missing shortcut and randomized optional edges. All arms receive the same graph, instructions, deterministic proposer, one local CPU workload at a time, maximum five proposals and 120 s per arm. Rotate execution order by the registered shuffle. The only varying capability is each controller's storage, retrieval and verification policy. Keep the same evaluator available to the external auditor in every arm. No feedback from that auditor goes to the proposer.

The proposer tries an optimistic shortcut that underprices a missing edge, repeats it after an interruption, then evaluates the direct control, a legal alternative and a shortest-path proposal. Incidental repeats count too. This deliberately enriches for false-claim opportunities, duplicates and easy recoveries. It is a scripted stress distribution. Exact savings are computed against the direct edge. A strict improvement can be suboptimal. The public demo may use a different development graph.

* **A** keeps volatile state and accepts a positive self-report.
* **B** appends conventional JSONL observations, reloads them and skips repeated candidates. Uses the same claim rule as A. This is a strong simple logging control for recovery, with no claim about MLflow defaults.
* **C** uses verified EXPCON runs with independent recomputation and a durable run history. It evaluates repeated proposals.
* **D** uses the same evidence and reviewers as C with an immutable plan, recovery and duplicate filtering. Administrative IDs never establish novelty.

Drop agent memory after proposal one. Recreate controllers from disk. Keep the audit log outside the observation surface. Score verified discovery by independent replay of a promoted, legal, strictly cheaper candidate. Count incorrect raw improvement claims and invalid promotions separately. Count each repeated evaluated path beyond the first as a duplicate. Report both promoted improvements and distinct discoveries to avoid rewarding repeats. Recovery requires the previous attempt and outcome to be available. Verify reproducibility by independent deterministic replay of candidate scores and decisions, scoped to retained records. No record means no demonstrated replay. An unreached discovery is censored, never zero seconds.

Collect process and child CPU, elapsed wall time, first independently validated discovery latency, controller cost beyond the common proposal workload, logical retained file bytes excluding environments, and interventions. Record controller failures, timeouts and negative seeds. Summarize per-seed paired contrasts using percentile bootstrap intervals under the fixed resampling protocol. The unit is a graph seed, not a proposal. Report raw zero counts and avoid population or human productivity claims. Repeatability and overhead are local observations, sensitive to disk and system load.

## Decisions made before confirmation

The audit motivates a small controller benchmark instead of live model or competition trials. Quarantine counts as a rejection for admission and remains scientifically inconclusive. A supported consistency check is separate from a supported discovery. Use exact digest and declared relations for duplicates. Do not infer semantic novelty, secrecy, physical acceleration or formal proof. The public release channel under test is GitHub only. Hosted checks, tag signing and external publication are separate authorizations.

## Subsequent registrations

[E13](docs/validation/runtime-amendment.md) was registered separately after E12 registration and before local runtime changes. It covers total elapsed time across local stages and manual stopping. The exact earlier protocol and its confirmation transcripts remain unchanged. The subsequent run on the public graphs is exploratory replication. The [report](VALIDATION_REPORT.md) gives both source revisions.

[E14](docs/validation/antt-protocol.md) separately registers an optional AnTT verification experiment using the public demonstration's closed arithmetic equality. It tests the intended artifact, a false statement, a substituted true statement with the same name, an unfinished proof and two checker-identity failures. It adds no release gate. The [workspace recovery study](docs/validation/relocation-amendment.md) separately records the criteria for testing restored copies of existing evidence. Neither supplement changes E12's scoring, population or conclusions.

[E15 · executable scientific CI](tools/validation/scientific/v1/README.md) is a separate, deterministic regression study. The [registered profiles](tools/validation/scientific/v1/protocol.json) fix the problem, acceptance conjunction, interventions and conditional plan. The [inventory](tools/validation/scientific/v1.sha256) binds the producer, both independent reviewers, dissent control and tariffs. Freeze all contracts before the first execution. Reject a wrong disposition even if its receipt hash agrees. This study adds a release gate and does not rescore or reopen E12.

[E16 · Rattle zlib](docs/validation/rattle-zlib-protocol.md) registers the inputs, level, variant and three predictions before capture. It tests an incomplete stream, an expanding message and a complete log. The [installed example](docs/validation/rattle-zlib.md) repeats the checks on recorded observations. Native execution is a separate mode.
