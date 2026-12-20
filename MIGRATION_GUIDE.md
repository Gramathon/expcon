# Migration and rollback · 0.2.0 to 0.3.0rc1

**Keep the current controller and historical workspaces intact.** Install the candidate into a new virtual environment and use a disposable workspace. In particular the research checkout with local GPU patches is a separate product configuration. This candidate omits those unpublished changes.

## Choose the compatibility path

| Existing use | Candidate behavior | Action |
|---|---|---|
| Frozen v1 or older bundle identity | Historical contract and execution identities are retained. A v1 result still trusts producer observations. | Leave existing files unchanged. Check identity and evidence on a private copy. |
| Unsealed selected report | A legacy report may appear under `historical_*` with `adjudication_current: false`. | Keep the original record. Explicit verification and adjudication can append reports on an authorized copy. A stale verdict is unsuitable for promotion. |
| Repeat initialization, freeze or collection | Conflicting replacement is refused. Retry returns retained state where supported. | Choose a fresh path for a genuinely new experiment. Reuse the original key after an uncertain dispatch. |
| Reviewed experiment | Schema 2 uses a required pin set, case maps and strict acceptance. Earlier tools cannot interpret the new contract. | Author a new reviewed draft only after approval. Do not convert a frozen v1 file in place. |
| Local timeout | Without a declaration the existing 300-second limit per stage remains. | For a new draft, add `execution.max_runtime_seconds` or initialize with `--max-runtime-seconds`. Legacy controllers may ignore this field. Require runtime capability discovery. |
| Packaged CPU example | The sample now rejects overlapping train and test identifiers even under Python optimization. Its script digest has changed. | Keep the script, bundle and reference measurements originally frozen with each old run. Use a fresh example directory for new validation. |
| MCP / Pi | Catalog v2 retains the 23 prior inputs. Additional status and error fields distinguish current decisions and independent review. | Update controller, client allowlists and skills together. Check `expcon_doctor` before using new controls. |
| Campaign | A plan references frozen local schema 2 arms. Its budget covers only its own reservations. | Register a new plan explicitly. Standalone records remain history. No automatic import or retry. |

## Test in isolation

Record the original controller location, version, source revision, local modifications, environment lock and tool configuration. Retain an authenticated inventory and a full backup, including ignored research files, journals, inputs, evidence seals and external dataset references. Keep confidential material in authorized storage. Stop admitting new jobs to a workspace before taking a migration snapshot. Preserve in-flight attempts under their original controller.

The [compatibility script](tools/validation/v1_migration.py) constructs a new v1 study using a separately verified [0.2.0 wheel](https://github.com/Gramathon/expcon/releases/tag/v0.2.0) and checks it read-only with the new installation. Run from this checkout with two absolute interpreter paths, each in its own installed environment.

```bash
scratch=$(mktemp -d)
"$OLD_PYTHON" -I tools/validation/v1_migration.py create "$scratch/legacy"
"$NEW_PYTHON" -I tools/validation/v1_migration.py check "$scratch/legacy"
```

[Recorded output](docs/validation/v1-migration.json) covers one v1 fixture with 91 inventoried files. Also run the [demo](docs/validation/README.md), [campaign example](docs/campaigns/README.md) and independent backend-specific tests. Compare hashes, output bytes or registered equivalence tolerances, error paths, runtime receipts and recovery from a fresh client. A matching version string alone is insufficient.

## Verify the copy itself

Keep the complete directory layout below `.expcon`. Older journals contain absolute paths from the original host. The candidate interprets the retained evidence reference by run and selected version inside the current workspace. It does not rewrite the journal, borrow files from the previous location or choose a newer version. Original paths in historical metadata remain descriptive. Use the controller's artifact view and current result. If the selected version is absent, restore that exact version from a trusted backup. A symlink to a live workspace is unsuitable for an independent copy.

The [relocation controls](tests/research/test_relocation.py) cover an unavailable source, a live source with a damaged copy, missing selected versions and linked evidence. The [additional validation protocol](docs/validation/relocation-amendment.md) also checks copied study data. Treat virtual environments, external input paths, device leases and pending workers separately. A moved evidence store does not move a running job.

## Change clients deliberately

Point a disposable client at the candidate's absolute `expcon-mcp` executable, with `--stdio --workspace` and the copied workspace. Test [tool discovery](docs/agent-integrations/README.md), history, evidence currentness and an approved new study. Use `expcon skill status` on the intended target, review any differences before replacing a skill and preserve the original. Do not mix controller generations writing the same workspace.

The private GPU harness still requires independent checks of controller source binding, device identity, lease behavior, receipts, failure controls and agreement against reference workloads. No change of that installation is authorized or recommended by the public CPU checks.

## Roll back

Stop new requests to the candidate. Request a local stop for any disposable active runs that must end and confirm the terminal status. Reconcile queued, remote or ambiguous work before retrying. Preserve the entire candidate workspace and environment, including negative and interrupted attempts. Repoint the client, executable and skill to the recorded previous versions and resume **only** against the original compatible workspace. Verify the old version, inspect frozen identities on a copy, and check pending work before reopening admissions. Keep schema 2 contracts, campaigns and new runtime policies with the candidate for inspection. There is no lossless downgrade of those policies to schema 1.
