# Release readiness · v0.3.0-rc.1

**RELEASE_READY_WITH_LIMITATIONS** for evaluation of the local Linux release candidate. Use a fresh, trusted workspace and the exact validated distributions. Publication and migration of operational installations are separate decisions. The [audited public baseline](BASELINE_AUDIT.md) is v0.2.0.

## Basis for the decision

The [packaging rehearsal](docs/validation/engineering-gate.json) records the revision `ebc3c15aca12416d290b58d391d0fafbc4649187`. The rehearsal ran in a clean clone on one Linux x86-64 host. It precedes the optional AnTT study and subsequent documentation updates, which affect the source distribution. The [release procedure](docs/RELEASING.md) requires the complete checks again after any changes, including documentation. For a particular distribution, inspect the **accompanying** `validation-summary.json` and its `commit`. The historical report here cannot authorize a different revision. Authenticate the source separately. All locally generated summaries and checksums are unsigned.

| CPython | Tests passed | Live skips | Statement and branch coverage | CPU checks | Installed demo |
|---|---:|---:|---:|---|---:|
| 3.10.12 | 425 | 2 | 76.39% | 6/6 | 4.50 s |
| 3.11.16 | 425 | 2 | 76.39% | 6/6 | 3.85 s |
| 3.12.13 | 425 | 2 | 76.39% | 6/6 | 3.63 s |

Both skips per interpreter are opt-in live Kaggle cases. Counts are per interpreter on the same suite. The CPU study independently recomputed held-out metrics from saved models. Five trained runs supported the frozen rule and a zero-epoch control was negative on each interpreter. Demo time excludes environment installation. A separate [installation with an empty dependency cache](docs/validation/wheel-demo.json) included installation and independent replay.

| Gate | Evidence and boundary |
|---|---|
| Source | Clean branch from the published commit, locked development and Pi dependencies, metadata and schema consistency, Ruff, scoped formatting, mypy and release controls. [Decision ledger](ARCHITECTURE_DECISIONS.md). |
| Research | [E01–E13](VALIDATION_REPORT.md) passed their engineering controls. The E12 claim concerns a fixed proposer on 12 synthetic graphs. Confirmation and subsequent replication remain separate. |
| Scientific CI | [E15](docs/validation/scientific-integrity.md) is now mandatory. Require independent replay on the exact release wheel and inspect `reports.scientific` in the accompanying summary. The earlier packaging rehearsal predates this gate. |
| Compatibility | [One public v1 fixture](docs/validation/v1-migration.json) with all 91 files unchanged. Exact [prior signatures](tests/mcp/fixtures/inputs-v0.2.0.json) in a 34-tool MCP catalog. |
| Packaging | Repeated wheel, normalized sdist and Pi package builds compared byte for byte. [Cross-permission check](docs/validation/candidate-permissions.json) under 077 and 022. Clean installations of the wheel and sdist outside the checkout. No cross-host binary reproducibility claim. |
| Operation | Installed CLI, skill, stdio MCP, Pi and pinned SoL-Pi integration, controller-owned stop and timeout, independent replay of the route study and [recorded Rattle zlib streams](docs/validation/rattle-zlib.md), [Codex recovery and Claude Code connection](docs/validation/client-recovery.json). No model calls. |
| Release | Verify the five entries of `SHA256SUMS` in the supplied six-file release directory. Check the source commit, build identities and test evidence in `validation-summary.json`. Review hosted gates separately. |

## Publication and migration blockers

* **GitHub.** Review the commit, hosted tests and branch/tag controls. A tag push can publish immediately through the [existing workflow](.github/workflows/publish-release.yml). Obtain explicit approval before any external action. The local results cannot substitute for hosted provenance.
* **PyPI.** The direct [package record](https://pypi.org/pypi/expcon/json) identified a different project, expCon 0.1.0. [Name normalization](https://packaging.python.org/en/latest/specifications/name-normalization/) makes capitalization ineffective. Two possible alternatives returned 404 at audit time, [expcon-control](https://pypi.org/pypi/expcon-control/json) and [expcon-research](https://pypi.org/pypi/expcon-research/json). That establishes no rights or availability. Resolve naming, maintainership and any distribution metadata changes first. Keep the current CLI and wheel name for verified direct installs. No npm publication is proposed.
* **Trusted publication.** For an authorized future PyPI project, bind its exact owner, repository, workflow and a protected environment using [the pending publisher procedure](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). Restrict identity-token permission to a dedicated publishing job consuming already verified assets. Review the [PyPI trust boundary](https://docs.pypi.org/trusted-publishers/security-model/) and rehearse on a separately approved test project. No publisher was configured.
* **Operational deployment.** The existing research installation uses unpublished GPU functionality. Public CPU compatibility provides no migration authorization. Preserve it and use [the independent migration and rollback plan](MIGRATION_GUIDE.md).

## Scope

The [trust model](TRUST_MODEL.md) excludes a hostile local account. Real providers, physical accelerators, hard process containment, truly blinded evaluation, model-driven sessions and operating systems outside the Linux matrix remain unverified. The copy-only archive, four-policy benchmark and optional [AnTT probe](docs/validation/antt.md) are experimental. The AnTT probe and the native Rattle build are outside release gates. No proof of the controller, performance gain, semantic novelty detector, competition effect or agent-productivity improvement is supported. See [the roadmap](RELEASE_ROADMAP.md) for the evidence needed next.
