# Operator checklist

Use this with the [trust model](../../TRUST_MODEL.md). The supported deployment is a trusted Linux host. A research workspace can contain executable code, inputs and confidential history.

## Before authorizing compute

- Confirm the controller path, version, dependency environment and workspace with `expcon doctor --json`. Use a fresh, separate research workspace for a new project.
- Review the scientific question, output paths, fixtures, input declarations, stage invocations and budget. Inspect verifier sources and pins separately. Prevent an untrusted actor from modifying the operator's trust store or the frozen records.
- Decide who may approve a new experiment, freeze, submit, stop or export. An unrestricted shell on the same account can bypass the MCP tool boundary. Use external OS and scheduler controls where enforcement is required.
- Keep secrets outside the workspace and reports. A file included in a source tree, invocation or artifact can enter an archive. For a hidden test, keep the test custodian and evaluation host separate.

## Before accepting a claim

Inspect the frozen lock and expected bundle ID. Validate before each operation. Match the concrete attempt, backend and environment to the claim. Require selected evidence verification, an eligible lifecycle state and a current adjudication. Schema 2 additionally needs agreement on the terminal metric and all gates. Check that the measurement really answers the intended question. Preserve contrary results and any incomplete attempt.

Before a public export inspect the actual file list, provenance, notes and fixture content. Independently authenticate any release digest used to verify a download. Keep protected copies of run and evidence identities. Content addressing supports integrity checks on bytes within this trust boundary.

## If something changes

Quarantine the affected results, preserve original bytes and trusted anchors, and halt promotion. Inspect status and event history first. An unknown submission may still be consuming resources. Never signal a recorded PID manually. Recover the original request or reconcile it with the provider. Any change to science, checker identity or a frozen time limit calls for an explicitly reviewed successor. Follow [migration and rollback](../../MIGRATION_GUIDE.md) and report suspected security issues through [the private channel](../../SECURITY.md).
