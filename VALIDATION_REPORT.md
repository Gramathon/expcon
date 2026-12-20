# Validation report · EXPCON 0.3.0rc1

**Result in scope.** Under a fixed sequence of proposals, the reviewed controllers admitted no invalid improvements in the twelve registered graphs. They admitted exactly as many distinct valid improvements as the simpler controls and took considerably longer. A small JSONL logger matched the campaign on duplicate suppression and recovery. There is no measured improvement in discovery rate, model reasoning or competition performance.

[Preregistration](VALIDATION_CAMPAIGN.md) · [Machine-readable protocol](docs/validation/protocol-v1.json) · [Measurement definitions](docs/validation/benchmark.md) · [Local release gates](RELEASE_READINESS.md)

## What was registered and when

* The [baseline](BASELINE_AUDIT.md), decisions and E01–E12 were recorded in local Git commit `1301ad5fd1afdf00fa39e9acfd6fb666e500212b`. This is internal ordering without third-party timestamping.
* Development used seeds 7 and 19. Confirmation used source `62bf31643f1eac5b9652a68ad58bdfc96c5be7a6`, CPython 3.12.13 and [twelve registered plans](docs/validation/confirmation/registration.json). All twelve were frozen and bundled before the first block ran. The [report](docs/validation/confirmation/report.json) records seed, run and evidence identities and the public [traces](docs/validation/confirmation/traces). E12 conclusions apply to that implementation.
* The [E13 amendment](docs/validation/runtime-amendment.md) in `ab73f110c4a9a247d8b24deac5937255a5dda01e` covered a new user requirement. The time budget and manual stop were implemented after the original study. No confirmation trace, scoring rule or allocation was changed. [Exploratory replication](docs/validation/replication/report.json) on `af7f57e0378947ff074fa23c5fb3dfa1fc8905d7` used the same public graphs. It is not a fresh holdout.

## Engineering controls

The linked tests are executable controls on disposable local workspaces. The three-interpreter result and installed-package checks are recorded separately in [release readiness](RELEASE_READINESS.md). E09 and E10 describe the exact scope of this candidate.

| ID | Observed result | Source and boundary |
|---|---|---|
| E01 | v1 hashes, bundle ID and evidence verified across the released wheel and candidate. All 91 inventoried historical files were unchanged. The trained and untrained CPU controls retained their outcomes. | [Migration evidence](docs/validation/v1-migration.json), [vectors](tests/research/test_verification.py), [CPU check](docs/validation/cpu-control.json). One generated fixture cannot certify private patches. |
| E02 | A duplicate draft, changed report, missing seal, altered evidence, output link, early adjudication and repeated collection did not supply a new supported result. | [Selection controls](tests/research/test_verification.py) and [admission tests](tests/research/test_admission.py). Assumes trusted retained records. |
| E03 | Enumeration and edge relaxation agreed on a valid witness. Disagreement, timeout, malformed JSON, changed pin, missing material and prerequisite failures withheld support. | [Review controls](tests/research/test_verification.py). Common-mode errors remain possible. |
| E04 | A fresh controller recovered the prior result, registered hypothesis and eligible action. Uncertain dispatch blocked a second attempt. | [Campaign controls](tests/research/test_campaign.py), E12 process restart. No model history or crash during disk flush was simulated. |
| E05 | Administrative relabeling hit the duplicate gate. An intervention passed. Replication required a matching declared design. | [Campaign controls](tests/research/test_campaign.py). A text rewrite can evade exact matching. |
| E06 | A saving estimate of 13 from a missing hop was quarantined. The valid direct route was negative. An optimal detour supported saving 8. | [Demo](docs/validation/demo-output.txt), [negative control](docs/validation/campaign-example.json) and [forged-claim tests](tests/research/test_verification.py). |
| E07 | Disjoint case maps and disjoint local files passed. Shared IDs or canonical content, corrupt pins, missing datasets and exact confirmation files in declared source, inputs, configuration, local datasets or the dependency lock failed. | [Partition tests](tests/research/test_verification.py), [exposure tests](tests/research/test_admission.py), [initial failures and correction](ARCHITECTURE_DECISIONS.md). Secrecy and arbitrary data dependence remain untested. |
| E08 | Negative control → eligible intervention → registered replication → promotion. Other controls exercised parallel eligibility, quarantine, budget stop, exhaustion, unknown attempts and withdrawal of promotion after tampering. | [Recorded sequence](docs/validation/campaign-example.json) and [graph tests](tests/research/test_campaign.py). Standalone jobs are outside the budget. |
| E09 | Second exports added zero payload bytes. Corrupt objects and manifests failed verification. No source inventory changed. | [Storage controls](tests/research/test_archive_compute.py) and byte accounting below. |
| E10 | The replication's required route output was byte-equal, from a distinct run with the same bundle and observed environment. The changed control differed. An unsubstantiated local accelerator label was refused. | [Compute controls](tests/research/test_archive_compute.py). Physical execution remains unattested. Speedup and operational readiness remain unevaluated. |
| E11 | The 23 prior input signatures were retained in the 34-tool catalog. Codex saw all 34 input and output schemas and recovered the two demo decisions by design and run ID. Claude Code connected. The controller exercised CLI and MCP error paths, campaign continuation and stop. | [Interface tests](tests/research/test_interfaces.py), [transport tests](tests/mcp), [discovery](docs/validation/client-discovery.json), [recovery](docs/validation/client-recovery.json), [installation](docs/agent-integrations/README.md). No LLM inference. |
| E12 | All 12 registered blocks passed the joint acceptance predicate. The external replay retained invalid claims, negative results and costs. | [Independent scoring](tools/validation/routes/audit.py), [nested record audit](tools/validation/routes/records.py), [negative benchmark controls](tests/research/test_benchmark.py). |
| E13 | Two stages sharing a short limit timed out. A manual stop from another client ended the worker's process group. Early output could not earn support. Successful runs retained the configured limit and the omitted setting preserved the historical default. | [Runtime controls](tests/research/test_runtime.py), [installation smoke](tools/validation/runtime_smoke.py). Local POSIX scope only. |
| E14 · optional | Two AnTT kernels accepted both the registered equality and a substituted true equality with the same name. Only the registered proof earned support. The false and incomplete artifacts were also quarantined. | [Methods, controls and trust assumptions](docs/validation/antt.md), [transcript](docs/validation/antt-report.json), [fresh checkout](docs/validation/antt-reproduction.json). Outside release gates. |

### CPU and storage observations

The [local CPU regression](docs/validation/cpu-control.json) used a fixed 256-example test partition. Five trained runs yielded accuracy 0.90625 and log loss 0.337026. A zero-epoch control yielded 0.55078125 and 0.693147. The [standard-library check](tools/validation/independent_check.py) remeasured the saved weights and checked six byte inventories. This verifies scoring and custody without independently retraining the model. The median paired controlled execution overhead was 0.904 seconds, excluding other lifecycle phases. It is one host measurement.

The [three-run archive example](docs/validation/campaign-example.json) referenced 691,560 logical bytes. Unique objects consumed 654,735 payload bytes plus 27,486 bytes of manifests. File blocks were 983,040 bytes on this filesystem. Each source inventory covered 89 files. No original file changed and no original was deleted. Deduplication of payloads therefore establishes no net disk saving in a copy-only export. No extrapolation to the private archive is warranted.

### Recovery across workspace paths

An [additional study](docs/validation/relocation.md) followed a failed migration control. A damaged copy could borrow the original workspace's evidence. Selection now resolves the retained run and version strictly inside the current workspace. The relocated v1 fixture, six-run CPU study and all 24 retained graph blocks passed. Independently corrupted CPU copies failed. Across two separate archive stores the 24 exports referenced 137,161,164 logical bytes and wrote 32,920,913 unique object bytes. Repeating each export wrote zero additional object bytes. All 24 manifests were verified from archive-only copies. This does not test full environment restoration. [Protocol](docs/validation/relocation-amendment.md) · [machine-readable observations](docs/validation/relocation-report.json).

### Additional release checks

The [assembly controls](tests/release/test_release_gates.py) include mismatched source, interpreter and run identities, absent test modules and incorrect report counts. Two real mismatched reports and nine new fixtures exposed gaps in the earlier gate. The corrected checks rejected those mismatches. Four additional [optimized-interpreter cases](tests/release/test_optimized_checks.py) found assertions removed by Python `-O`. Explicit checks refused the invalid inputs. The optimized CPU study passed with the same five supported runs and one negative outcome. The [decision ledger](ARCHITECTURE_DECISIONS.md) records the scope, including the changed sample script identity.

## E15 · Installed scientific validation

The [packing protocol](tools/validation/scientific/v1/README.md) is evaluated separately on each candidate. The [scientific CI guide](docs/validation/scientific-integrity.md) explains how to obtain that build's `SCIENTIFIC_VALIDATION_REPORT.md`, raw observations, independent calculations, provenance manifest and reproduction steps. Compare the commit and wheel SHA-256 to the actual release assets. `reports.scientific` in the accompanying validation summary retains measured results across releases. A correct negative disposition passes this test. Each incorrect disposition, including a false rejection, fails it.

## E16 · Rattle zlib

The [registered test](docs/validation/rattle-zlib-protocol.md) used a 2,432-byte log and a three-byte message. The full log stream saved 2,135 bytes. The truncated stream appeared to save one more byte and yielded all the text, yet failed the complete-stream check. The short message round-tripped and grew by eight bytes. Its claim was unsupported.

A second live execution and a recorded replay matched the [three receipts](docs/validation/rattle-zlib-results.json). The independent reader parsed the DEFLATE body and checked the wrapper separately. The Python reader and reviewer share the host zlib library. The [guide](docs/validation/rattle-zlib.md) describes this limitation and the assumptions behind the Rattle build.

## E12 · Paired results

A volatile controller and B JSONL accept positive producer estimates. C and D recompute the witness independently. D adds an explicit campaign and a harness that coalesces repeated designs. Each graph got the same five proposals, CPU workload, starting information, deterministic proposer, 120-second arm limit, no language model or model tokens, and a process restart after the first proposal. Arm order was shuffled per seed. The outer controller registered and adjudicated each comparison. An independent program enumerated all 16 ordered subsets of the four interior vertices. All 48 arms completed. No time-to-discovery values were censored.

Totals over 12 matched graphs from the [primary report](docs/validation/confirmation/report.json). Reproducibility here means a retained record can replay the observed score and policy decision. A replayed decision may be incorrect.

| Outcome | A volatile | B JSONL | C verified | D campaign |
|---|---:|---:|---:|---:|
| Proposals | 60 | 60 | 60 | 60 |
| Evaluations | 60 | 48 | 60 | 48 |
| Incorrect raw claims | 24 | 12 | 24 | 12 |
| **Invalid promotions** | **24** | **12** | **0** | **0** |
| Verified improvements / distinct | 13 / 13 | 13 / 13 | 13 / 13 | 13 / 13 |
| Missed valid improvements | 0 | 0 | 0 | 0 |
| Duplicate evaluations | 12 | 0 | 12 | 0 |
| Recovered after interruption | 0/12 | 12/12 | 12/12 | 12/12 |
| Retained replay fraction | 0 | 1 | 1 | 1 |
| Human interventions | 0 | 0 | 0 | 0 |

Means per graph from the same report. Overhead is wall time beyond the measured common producer. Storage is logical retained bytes inside each arm excluding shared environments, outer auditing and private copies. A and B's first valid discoveries are identified by later replay. C and D pay for inline checking.

| Cost | A | B | C | D |
|---|---:|---:|---:|---:|
| Wall seconds | 0.4580 | 0.4436 | 9.4684 | 9.5183 |
| CPU seconds including waited children | 0.3901 | 0.3447 | 6.5747 | 7.0360 |
| Controller overhead seconds | 0.1753 | 0.2204 | 9.1769 | 9.2810 |
| First validated discovery seconds | 0.4401 | 0.4239 | 9.3091 | 9.1911 |
| Logical bytes | 0 | 516 | 1,409,629 | 1,162,333 |

Paired mean differences use 2,000 bootstrap resamples of the twelve whole graph pairs with seed 904 and percentile 95% intervals. The [report code](tools/validation/routes/report.py) and all contrasts are public.

| Contrast | Mean difference | Interval |
|---|---:|---:|
| C − A invalid promotions | −2 | [−2, −2] |
| D − B invalid promotions | −1 | [−1, −1] |
| D − C duplicate evaluations | −1 | [−1, −1] |
| D − C distinct discoveries | 0 | [0, 0] |
| D − C wall seconds | +0.050 | [−0.088, +0.192] |
| D − B wall seconds | +9.075 | [+8.919, +9.275] |
| D − C logical bytes | −247,296 | [−251,337, −243,526] |

A constant contrast reflects this deliberately repeated failure pattern. It says little about the probability of future false positives. Feedback from independent checking did not change the proposer. The sample is small, public and deliberately enriched for missing edges. B is a hand-written logger with retrieval. The results cannot be attributed to any named tracking product.

### Replication and reproducibility

On the [runtime-enabled replication](docs/validation/replication/registration.json) all counts and retained replay fractions above were identical. Mean wall seconds were 0.4605, 0.4643, 9.6187 and 9.9276 in A–D order. Reusing the same seeds and host adds no independent population sample. A time difference between these two runs does not isolate the cost of the runtime control.

```bash
python3 -B tools/validation/routes/replay.py docs/validation/confirmation --expect confirmation
python3 -B tools/validation/routes/replay.py docs/validation/replication --expect replication
```

These checks replay public transcripts and statistics, including the scoring-code digests. They cannot independently authenticate the original host, remeasure timing or reconstruct the withheld raw workspaces. To collect a new exploratory study see [reproduction instructions](docs/validation/benchmark.md). Do not optimize against the exposed confirmation set. A new efficacy claim requires a new independently registered population.
