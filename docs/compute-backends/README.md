# Local runtime and compute backends

## Put a total time limit on a local experiment

For a **new draft**, use `expcon init --name short_trial --title "Short trial" --max-runtime-seconds 900 --json`. Complete the workload, required outputs, data bindings, hypothesis and acceptance rule before freeze. In an existing draft, keep the actual stage list and add the field under execution. For example, this pair shares one 15-minute allowance.

```yaml
execution:
  allowed_backends: [local]
  max_runtime_seconds: 900
  stages:
    - {id: prepare, entrypoint: prepare.py}
    - {id: estimate, entrypoint: estimate.py}
```

Use a whole number from 1 through 2,147,483,647. The execution identity and frozen lock bind the setting. There is no post-freeze override. With the field absent, the inherited limit remains **300 seconds per stage**. Stop is available in either case. For a frozen plan that needs different timing, retain it and propose a successor with the change declared.

## Launch, observe and stop

Use a validated frozen experiment whose diff is clean and bundle has been verified. Run commands in its workspace. Replace the example reference, use a fresh request key per intended attempt, and use the returned run ID. Inspect the contract and validate before each operation. Check each response before proceeding.

```bash
ref=experiments/short_trial_v001
expcon inspect "$ref" --json
expcon validate "$ref" && expcon run "$ref" --backend local --detach --idempotency-key trial-01 --json
# Use the returned run_id in place of RUN_ID
expcon validate "$ref" && expcon status RUN_ID --json
expcon validate "$ref" && expcon stop RUN_ID --json
expcon validate "$ref" && expcon status RUN_ID --json
```

* The detached CLI supports local CPU execution and workspace input paths. Use `--input NAME=PATH` for declared files. It does not persist environment bindings. After an uncertain response repeat the identical request with the same key. A new key requests another attempt. A foreground run can also be stopped from a separate terminal in the same workspace.
* `STOP_REQUESTED` acknowledges intent. Poll until a final result. During execution, inspect `stage_id`, `elapsed_seconds`, `remaining_seconds` and `stop_requested` under `runtime`. Each response is a snapshot. During setup `stage_id` can still be null. The remaining total is null when no total was declared. If the deadline fired first, the final result stays `TIMED_OUT` even when a stop arrived during cleanup. A request arriving after normal completion cannot retroactively change the outcome.
* Timeout and stop yield `TIMED_OUT` and `CANCELLED` under `runtime.outcome`, respectively. Both end at `FAILED_EXECUTION`. Preserve partial files and logs for diagnosis. Do not fetch them as successful results. A failed execution cannot support the hypothesis. A campaign has spent that attempt.
* The [worker's clock](../../src/expcon/runner/runtime.py) is monotonic and shared across ordered stages, including stage setup. Preflight, queuing, bundle handling before stage execution, collection, verification and adjudication are outside it. The worker checks at stage boundaries and polls an active process at approximately 0.2-second intervals. It sends SIGKILL to the launched POSIX process group. There is no graceful application checkpoint, restart guarantee or hard real-time bound. A dead worker, a blocking system call or a descendant that leaves the group needs independent supervision. Never signal an arbitrary PID from a record.
* [Installed smoke test](../../tools/validation/runtime_smoke.py) builds disposable drafts, deliberately writes an early answer, and checks timeout and manual stop separately. [Regression controls](../../tests/research/test_runtime.py) cover the total across stages and the successful path.

## Adapter boundaries

| Substrate | Scope of this candidate | Limits |
|---|---|---|
| Local Linux | CPU stages, declared inputs, evidence, wall time, observed child CPU and local manual stop | Unprivileged, same host identity. No scheduler or resource isolation. |
| Kaggle | Existing optional [provider transport](../../src/expcon/backends/kaggle.py) and offline tests | No live execution in this programme. Explicit authorized kernel and credentials needed for a live test. |
| Tinker | Optional [service integration](../../src/expcon/backends/tinker.py) | Provider capabilities and account access must be established independently. |
| Colab | [Existing integration](../../src/expcon/backends/colab.py) and compatibility checks | No newly certified remote environment or cancellation. |
| GPU, FPGA, serial device, local or remote model | Can produce versioned artifacts or external receipts for a declared experiment | Private GPU leases and hardware drivers remain separate. A label or attached device confers no physical attestation. |

Remote submission with a local limit is blocked. Campaign dispatch supports local reviewed arms. Use a scheduler for cross-host quotas, eviction and device leases. Confirm interpreter, dependency lock and actual device availability before committing to an experiment. A missing capability must leave the frozen science intact.

## Compare two runs

After verification, `expcon resources RUN_ID --json` reads sealed environment and stage observations. Before verification, runtime information is operational and other measurements can be unavailable. `expcon compare REF_RUN NEW_RUN --output route.json --json` compares **one required output** by digest. Inspect distinct run IDs, same design, bundle and environment separately. The [comparison code](../../src/expcon/evidence/comparison.py) leaves physical execution unattested, performance and readiness unevaluated, accelerator and transfer seconds unknown. Child CPU includes observed waited children and can include unrelated work in a shared controller process.

For stronger claims collect a matched reference, signed device receipt where available, runtime and driver versions, firmware or bitstream digest, clocks, inputs and output witnesses. Measure setup, transfer, synchronization, queue, computation and total elapsed time separately. Repeat under matched load and report uncertainty. Operational readiness additionally needs reliability, failure recovery, cost and deployment checks. Only scoped output equivalence and local accounting were tested in [E10](../../VALIDATION_REPORT.md).
