# E13 · Local wall time and manual stop

**Registered 19 December 2026 after E12, before runtime implementation.** The user requested a total time limit and manual stop for local experiments during release preparation. The E12 study was already running on revision `62bf31643f1eac5b9652a68ad58bdfc96c5be7a6`. Its contracts, scoring code, observations and tests of the original hypothesis stay fixed. E13 is a separate release requirement. No E12 claim extends to the exact timing of the later runner.

## Observation and decision

LocalBackend previously used one fixed `communicate(timeout=300)` per stage and `cancel` returned false. A user could neither set an overall execution budget nor reliably stop an active local run through the controller. Killing a frontend may leave work running. A persisted process number can be stale.

**16 REQUIRED_FOR_RELEASE.** Support an optional positive whole number of seconds in `execution.max_runtime_seconds` for local runs. Bind it before freeze. A declared limit spans all local stages, replacing the historical 300-second allowance per stage. Preserve that default when absent. Block dispatch to an adapter which cannot enforce the requested limit. Accept stop intent by run ID. The worker that created the process owns termination. No client may signal a PID read from an old file. Keep execution, evidence and scientific status separate.

The clock starts with local stage execution and includes successive stages and stage setup. Preparation, remote queues, evidence handling and independent review have separate responsibilities. A stop request is asynchronous. Require a distinct final outcome. Preserve diagnostic logs and incomplete output without admitting it as successful evidence. The existing campaign budget counts the attempted run. No automatic retry, resource lease, pausing, checkpoint resumption or provider cancellation is added.

## Falsifiers and controls

* A frozen limit change goes unnoticed, a nonpositive, fractional or boolean value passes, or a backend silently ignores the declared limit.
* Two individually short stages exceed the total while execution is still reported successful. Check the complementary generous-limit case and the inherited default.
* A manual stop or a timeout leaves the controlled process group producing later work, launches another stage or yields a successful claim even with an apparently valid early output.
* Unknown, completed or remote runs can be signalled, an old stop request changes a different run, or repeated stop requests change the selected terminal outcome.
* The CLI and MCP disagree on capability, request or terminal status. A new client cannot recover the state or the frozen limit.
* A normal completed run with a generous limit loses valid verification or baseline compatibility.

Run disposable CPU subprocess tests and a clean installed smoke check. Rerun the development workload after the change and replay the existing confirmation transcripts without using those graphs for optimization. Report the interruption state, remaining limitations and platform scope in [validation](../../VALIDATION_REPORT.md).
