# Baseline audit · 19 December 2026

## Source of record

The [GitHub release](https://github.com/Gramathon/expcon/releases/tag/v0.2.0) published on 18 November 2026 at 08:55:12 UTC is **v0.2.0**. The [tag](https://api.github.com/repos/Gramathon/expcon/git/ref/tags/v0.2.0), peeled tag in the tags API, remote main and signed release summary resolve to [b78ea9e5aa155bc9e175d7f587eabeba0907802b](https://github.com/Gramathon/expcon/commit/b78ea9e5aa155bc9e175d7f587eabeba0907802b). The commit predates publication. Local main and origin/main were stale at a6a36d8 and 94134bc. No local tags were present. The release worktree started clean at the published commit.

Downloaded all six GitHub assets. All five listed files passed `sha256sum -c SHA256SUMS`. All six passed `gh attestation verify` with the repository, publish workflow, source digest and tag ref pinned. The local gh client required a writable XDG cache for Sigstore. The wheel's Python modules and resources match the tag and the separate user tool installation byte for byte. The summary contains 1,559 JSON entries, including three installation, three independent CPU and two Pi reports. Counting those entries as tests would inflate the evidence.

| Published payload | SHA-256 from the release API and downloaded checksums |
|---|---|
| Python wheel | `154b7be7bd64d43c303e5335f2d3bb09b3b7ae5a8d10ed1fae8b5e35f4a845ce` |
| Source archive | `79ed0e8514415593064375ef2a3e6f6888ce37afa012f967c7e619ab293096db` |
| Pi package | `900efbc942779a26a3e4c1bbfb737602376866cb1e2c11abc6c0ad62dcbcd736` |

## Reconciliation

| Area | Observation at the tag | Release action |
|---|---|---|
| Versions | Python, root npm, Pi and installed metadata agreed on 0.2.0. README, installation, release process and status JSON still anticipated publication. The dated distribution audit and recovery records concern earlier snapshots. | Correct current guidance. Keep historical evidence dated. |
| Artifacts | Tracked root SHA256SUMS matched both ignored local 0.1.0 files, unrelated to GitHub v0.2.0. The local build directory contained older material. | Scope checksums to their exact artifacts. Build from a clean tree. |
| Naming | [PyPI JSON](https://pypi.org/pypi/expcon/json) returned 200 for **expCon 0.1.0**, an unrelated expression converter. Both expcon-research and expcon-control returned 404 on the same date. | Use a verified GitHub wheel or this checkout. A 404 establishes neither availability nor ownership. No registry action. |
| Control | Contract v1, bundle v2/v3, scientific design v2, execution identity v2, evidence v2, run seals, staged local execution and numeric conjunctions already exist. | Preserve these identities and reuse the lifecycle. |
| Validation | The earlier 268 and 276 pass counts describe smaller snapshots. Status JSON's 278 matches this audit. | Report time, interpreter and scope with each count. |
| MCP / Pi | 23 decorated tools including history, proposal and decision records. Stdio and loopback HTTP. The Pi extension delegates to MCP. Agent skill metadata still declared 0.1.0 and schema 1. | Add protocol discovery and compatibility tests. Keep explicit operator trust outside agent tools. |
| Release gates | Four action workflows. Validation runs on Linux 3.10–3.12. Tag push can publish after gates. The manifest assembler accepted any nonempty set of JSON reports and marked it PASS. | Require meaningful reports, sanitize public output and test the release path without pushing a tag. |

## Before changing implementation

Isolated worktree and virtual environment, Linux x86-64, CPython 3.12.13, uv 0.12.5, pytest 9.2.0, Ruff 0.17.5, mypy 2.4.1, MCP 1.30.0. Node 22.23.5 with the committed npm lock. No provider job. Commands refer to the unmodified tag and fresh output directories.

```sh
uv sync --locked --group dev --python 3.12
uv pip check
uv run --no-sync python tools/check_quality.py
uv run --no-sync pytest --cov=src/expcon --cov=src/expcon_mcp --cov-branch
uv run --no-sync python tools/validation/run_study.py --output-root "$OUT/studies"
uv run --no-sync python tools/validation/independent_check.py "$OUT"/studies/*/validation.json "$OUT/independent.json"
python tools/check_distribution.py "$OUT/published"
python tools/release/check_pi.py "$OUT"/published/*.tgz
python tools/validation/check_installation.py --wheel "$OUT"/published/*.whl --interpreter 3.12="$(command -v python)" --report "$OUT/package-report.json"
(cd integrations/pi-expcon && npm ci --ignore-scripts && npm run typecheck && npm test)
```

* Dependency consistency passed. Lint passed, 17 files in the formatting scope, 54 source files type checked.
* **278 passed, two live Kaggle skips**, 62.23 s. Combined statement/branch coverage 70% (4,707 statements, 1,512 branches). Workspace generation 16%, MCP server 70%. Starlette TestClient and pytest-asyncio configuration produced deprecation notices.
* Six-run CPU regression and external recomputation passed. Five trained runs supported the frozen rule, the untrained ablation did not. Accuracy 0.90625 versus 0.55078125 and log loss 0.337026 versus 0.693147. Median paired execution overhead 0.842 s on this host. This excludes other lifecycle phases. Corruption and replay checks are part of the harness.
* Distribution and Pi contents passed. Independent clean installation of the published wheel and subsequent MCP extra passed. Pi types and all four unit tests passed. Hosted evidence for the original matrix is in the [published summary](https://github.com/Gramathon/expcon/releases/download/v0.2.0/validation-summary.json).

## Operational divergence and risk

The active branch `feat/e18-local-gpu` has ten modified tracked files and three untracked files. A byte comparison identified changes in contract operations, evidence collection and verification, runner backends and environment, service operations and MCP, plus a new GPU module. Other changes cover tests and docs. Santa's editable 0.2.0 installation points directly at that source. A wheel with the same version would remove the CUDA allocation, stage receipts, controller-source binding and related checks. The campaign also retains a previous lock patch, adapter tests, a Pi hardware extension, independent verifier source trees, replay wrappers, campaign state and custom remote drivers. A scan for separately vendored EXPCON trees outside virtual environments and run archives found no second source fork. Santa's Git HEAD was unborn. No assumption of a clean campaign checkout was made.

The audit used file reads, metadata aggregation, contract inspection, validation, diff and read-only evidence verification. No campaign workload, updater, replay script, fetch or adjudication was invoked. No research installation was changed. [Research lessons](SANTA_RESEARCH_LESSONS.md) gives the sampling boundary.

Code review identified four immediate risks. CLI initialization wrote an existing contract path, repeat CLI fetch could select a new version under a prior adjudication, a fetched candidate could receive a verdict before the verified transition, and a selected result could still look current after bytes changed. The execution label could also differ from the observed runtime. These became regression targets. No claim of a comprehensive security audit.

## Scope of the comparison

The candidate starts from the published tree. The GPU work remains independent and live. Tests on the published implementation provide the baseline for compatibility. They do not validate the private modifications or establish that an upgrade is safe for Santa.
