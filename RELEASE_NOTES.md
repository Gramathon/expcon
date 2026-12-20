# EXPCON v0.3.0-rc.1

**Local release candidate.** Python `0.3.0rc1`, Pi `0.3.0-rc.1`. The prior verified public release is [v0.2.0](https://github.com/Gramathon/expcon/releases/tag/v0.2.0). This document announces no publication. Use a reviewed checkout or an exact verified wheel. The [PyPI name](https://pypi.org/pypi/expcon/json) is unrelated.

## Try it

Run `expcon demo --workspace NEW_PATH` in a fresh installed virtual environment. A scripted proposer finds an apparently promising route, two checkers reject an absent edge, and the successor supplies a valid optimal witness. [Installation and reproduction](docs/validation/README.md) include the actual recorded output.

## What changed

- Optional [schema 2 review](docs/verification/README.md) pins verifier programs and case maps, supports prerequisites, checks unanimous observations and separates a designated endpoint and gates from proxy metrics.
- [Research campaigns](docs/campaigns/README.md) register local reviewed arms, controls, explicit replication, a run budget and conditional continuation. A fresh client can recover prior outcomes and checkpoints.
- [Local runtime controls](docs/compute-backends/README.md) add the frozen `execution.max_runtime_seconds` total, detached CLI runs, `expcon stop RUN_ID --json` and the MCP stop operation. Confirm the outcome with status. The inherited default stays at 300 seconds per stage.
- Selected evidence and reports are checked on current-result reads. CLI freeze and bundle verification accept `--expect` for the reviewed identity. Initialization, repeated fetch, premature adjudication and changed reports have stricter safeguards.
- Required-output comparison reports scoped byte equality and resource observations. Copy-only content-addressed export is experimental.
- The [agent catalog](docs/agent-integrations/README.md) adds schema discovery, history search, independent review, resources, comparison, campaign and stop operations. The original 23 tool input signatures remain covered. CLI, Pi and packaged skill instructions are aligned.
- [Executable scientific CI](docs/validation/scientific-integrity.md) runs an exact packing study through the installed CLI. It exercises a real optimizer, negative and invalid controls, independent review, transfer and campaign recovery. Release assembly rechecks the evidence against the exact wheel and retains comparable measurements in `validation-summary.json`.
- [Validation](VALIDATION_REPORT.md) includes a public four-policy comparison, negative controls, separately replayable transcripts, package and installation gates and a runtime amendment.
- The [sample CPU workload](src/expcon/resources/examples/cpu/model.py) and release checks enforce their acceptance conditions under Python optimization. The source export omits historical diagnostic workspaces. Use a full Git clone for the compatibility tests.

Run `expcon demo rattle-zlib --workspace NEW_PATH` to [check three compression claims](docs/validation/rattle-zlib.md) using recorded streams. The installed wheel exercises the complete review process without a native toolchain. Supply `--rattle-bin` to use the exact local Rattle build. The release gate checks recorded mode and independent reproduction.

The optional [AnTT experiment](docs/validation/antt.md) in the research checkout rejected a different true statement with the same theorem name. It adds no Rust dependency to the controller and provides no general formal-proof admission mode.

## Compatibility and limits

This is a pre-1.0 minor feature release with a release-candidate suffix, consistent with the project's version policy and [SemVer](https://semver.org/spec/v2.0.0.html). v1 support remains available. Newer v1 runtime settings require a capable controller. Unsealed legacy reports can be historical only and stricter admission can block permissive older workflows. There is no automatic conversion of frozen experiments. See [migration and rollback](MIGRATION_GUIDE.md).

Use trusted local Linux workloads. No OS confinement, proof-assistant guarantee, hidden-fixture guarantee, hardware acceleration or live-provider certification is claimed. Keep private GPU harnesses separate. See [trust model](TRUST_MODEL.md), [readiness](RELEASE_READINESS.md) and [known limitations](docs/limitations/README.md).
