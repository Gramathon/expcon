# Local execution

Inspect the draft and validate before operations. Include a total time budget
in `execution.max_runtime_seconds` before freeze if needed. Use a positive
integer number of seconds. The budget spans all local stages. Without it,
each stage retains its historical 300-second limit. Do not change a frozen
budget to work around a timeout. A budgeted run requires the local backend.

For a verified frozen bundle, `expcon run EXPERIMENT --backend local` waits
for completion. Use `--detach --idempotency-key REQUEST` for a durable local
request with workspace inputs. Reuse the same key on reconnection. Confirm
the run ID and read `expcon status RUN_ID --json`.

For an authorized stop, issue `expcon stop RUN_ID --json`. On MCP use
`experiment_stop` followed by `experiment_status`. A stop request is pending
until the worker confirms `runtime.outcome`. Preserve interrupted attempts
and partial files. A timeout or cancellation cannot justify promotion.

For a completed execution only, fetch and verify evidence. Run independent
review for schema 2 and retain the adjudication. A fresh client can inspect
`expcon result RUN_ID --json` and `expcon resources RUN_ID --json`. Never
treat a physical device label as proof of acceleration.
