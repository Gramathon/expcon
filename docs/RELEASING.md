# Releasing a reviewed revision

The last publication verified during the [baseline audit](../BASELINE_AUDIT.md) was v0.2.0. This guide describes the local v0.3.0-rc.1 candidate and the later authorized GitHub workflow. No registry publication is configured. A tag push can cause a **public release**. It is outside local validation.

## Reproduce the local checks

Use a clean Linux Git clone with uv 0.12.5, Python 3.10, 3.11 and 3.12, Node 22.23.5 and npm. Allow disk space for several disposable environments and test workspaces. Dependency downloads may need network access. The command runs reviewed repository code including CPU studies. Choose a fresh output directory outside the checkout. Avoid a host with research credentials or private workloads.

The release suite needs Git history and the original v1 compatibility fixture. Historical root workspaces and legacy reports contain local diagnostic paths. They remain unchanged in the clone. [Git archive](https://git-scm.com/docs/git-archive) uses [export exclusions](../.gitattributes) for those directories. The packaged demo, CPU workload and public study traces remain in the source snapshot. Inspect any export before sharing it. Neither checkout history nor a working directory belongs in the list of six release assets.

```bash
temporary=$(mktemp -d)
git clone https://github.com/NVlabs/SoL-Pi.git "$temporary/sol-pi"
git -C "$temporary/sol-pi" checkout --detach 219568034fa54ed121ede80961655e33dfb9d0e3
python3 -B tools/release/version.py --tag v0.3.0-rc.1
bash tools/release/validate_local.sh "$temporary/validation" "$temporary/sol-pi"
(cd "$temporary/validation/release" && sha256sum --check SHA256SUMS)
```

Use Python 3.11 or 3.12 for the standalone version script, or install the locked `tomli` dependency on 3.10. Override interpreter selection with `PYTHON310`, `PYTHON311` and `PYTHON312` set to absolute paths. The [script](../tools/release/validate_local.sh) uses a fresh HOME and disposable environments. It retains raw local diagnostics under the output directory. Inspect them privately. The local E15 evidence is under `evidence/scientific-release-v1`. Raw environment paths, fixtures, logs and provider details do not belong in public assets.

## What the release checks

1. [Version agreement](../tools/release/version.py) uses Python metadata as the source of truth. Python `X.Y.ZrcN` maps to Pi `X.Y.Z-rc.N` and proposed tag `vX.Y.Z-rc.N`. For a future version, review `--sync`, update uv and npm locks, citation, installed skill metadata, compatibility expectations and guides. Test the new commit independently. No in-place promotion of RC bytes to a different version.
2. [Python build](../tools/release/build.py) archives committed package inputs twice into distinct fresh directories. The builder uses setuptools 84.2.1 and [SOURCE_DATE_EPOCH](https://reproducible-builds.org/docs/source-date-epoch/) 1767225600. It normalizes source member order, times, owners and modes and builds each wheel from its normalized source. Build subprocesses use a 022 file creation mask and Pi files are staged with mode 0644. This leaves private research and evidence permissions unchanged. [Pi build](../tools/release/build_pi.py) packs a strict committed file list twice. Both compare SHA-256 values and record tool versions and source revision. Repeated local builds establish a narrower claim than cross-host reproducibility.
3. [CI](../.github/workflows/ci.yml) installs the locked dependencies, lints, checks selected formatting and types, collects test and coverage reports and replays the public study. New E12 executions use development seeds only. [Research integrity](../.github/workflows/research-integrity.yml) requires trained, ablated, corrupted and replayed CPU evidence. [Distribution checks](../.github/workflows/release-validation.yml) install the exact wheel and sdist off-tree, run CLI, skill, timeout, stop and MCP checks, and exercise both Pi configurations. The wheel must pass both the route demo and [recorded Rattle zlib demo](validation/rattle-zlib.md) with independent replay. The native Rattle build stays outside this gate.
4. [Scientific integrity](validation/scientific-integrity.md) installs the wheel from `python-dist` in a clean core environment. A second job reproduces the ordered controls from the downloaded evidence and exercises wrong-verdict copies. Release-branch PRs rehearse this gate. Inspect `SCIENTIFIC_VALIDATION_REPORT.md` and preserve `scientific-release-v1` and its manifest digest outside expiring Actions storage.
5. [Assembly](../tools/release/manifest.py) checks the expected assets, repeat builds, Python reports, test outcomes, CPU verification, installed software, Pi and transcript replay. The CPU study, test suite and installed package must agree on the exact Python version within each matrix job. The controller source inventory, CPU driver, protocol, run IDs, JUnit revision, selected case count and test module coverage are checked before assembly. If a hosted runner updates between jobs, inspect the different versions and rerun the matrix on a consistent installation. It independently replays the scientific evidence with the selected wheel and Git revision. It writes the measured outcomes and digests under `reports.scientific`. It emits allowlisted fields to `validation-summary.json`, generates release notes and hashes five files in `SHA256SUMS`. Preserve a separate trusted digest of the checksum file. [Gate tests](../tests/release/test_release_gates.py) include missing, malformed, mismatched and failing evidence. This still assumes an honest runner.
6. Check `validation-summary.json` against the intended Git revision, version and digests. Inspect the [readiness decision](../RELEASE_READINESS.md). Keep failed evidence. Make corrections in a new commit, rerun and never silently replace a published asset.

## Hosted gate and rollback

Only an explicitly authorized maintainer should advance the reviewed history, require hosted checks and protect tag creation. The [tag workflow](../.github/workflows/publish-release.yml) checks that the source is reachable from main, validates the peeled tag and reruns the gates. It assembles those exact validated binaries. A separate job requests GitHub build provenance. Publication verifies checksums and attestations, refuses existing releases, creates a draft, then publishes it. Check current repository permissions and rules separately.

For a published file, verify it with `gh attestation verify FILE --repo Gramathon/expcon --signer-workflow Gramathon/expcon/.github/workflows/publish-release.yml --source-digest COMMIT --source-ref refs/tags/TAG` against independently obtained values. See [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations). No local artifact gains that assurance from generation of a checksum. If a release fails, preserve it, communicate affected identities through approved channels and follow [rollback](../MIGRATION_GUIDE.md).

The [package registry assessment](../RELEASE_READINESS.md) is separate. No PyPI or npm upload should be inferred from a GitHub release.
