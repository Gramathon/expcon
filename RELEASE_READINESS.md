# Release readiness · v0.3.0-rc.1

**Interim decision — NOT_RELEASE_READY pending validation of the exact source revision.** This is a local candidate for trusted Linux workspaces. No tag, repository publication, package upload or announcement is authorized by this assessment. The [audited prior release](BASELINE_AUDIT.md) is v0.2.0.

## Evidence required for the candidate

| Gate | Evidence |
|---|---|
| Source integrity | Clean isolated worktree from the published commit, consistent versions and locked dependencies. [Build procedure](docs/RELEASING.md). |
| Offline behavior | CPython 3.10, 3.11 and 3.12 on Linux with Ruff, scoped format, mypy, pytest and branch coverage. Two opt-in Kaggle cases may skip per interpreter. |
| Research controls | [E01–E13](VALIDATION_REPORT.md), including the independent CPU controls, frozen comparisons and runtime stop scenarios. |
| Distribution | Two byte-equal builds of the normalized sdist, wheel and Pi package. Clean off-tree installs of both Python distributions. |
| User surface | CLI, packaged skill, installed stdio MCP, scripted Pi and Pi with the pinned SoL-Pi source. Two demo decisions in under 300 seconds plus standard-library replay. |
| Provenance | Local `validation-summary.json` identifies the source revision, build reports, test gates and assets. Verify all five entries in `SHA256SUMS`. Local digests are unsigned. |

## Publication and migration blockers

* **GitHub.** Review the commit, hosted tests and branch/tag controls. A tag push can publish immediately through the [existing workflow](.github/workflows/publish-release.yml). Obtain explicit approval before any external action. The local results cannot substitute for hosted provenance.
* **PyPI.** The direct [package record](https://pypi.org/pypi/expcon/json) identified a different project, expCon 0.1.0. [Name normalization](https://packaging.python.org/en/latest/specifications/name-normalization/) makes capitalization ineffective. Two possible alternatives returned 404 at audit time, [expcon-control](https://pypi.org/pypi/expcon-control/json) and [expcon-research](https://pypi.org/pypi/expcon-research/json). That establishes no rights or availability. Resolve naming, maintainership and any distribution metadata changes first. Keep the current CLI and wheel name for verified direct installs. No npm publication is proposed.
* **Trusted publication.** For an authorized future PyPI project, bind its exact owner, repository, workflow and a protected environment using [the pending publisher procedure](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). Restrict identity-token permission to a dedicated publishing job consuming already verified assets. Review the [PyPI trust boundary](https://docs.pypi.org/trusted-publishers/security-model/) and rehearse on a separately approved test project. No publisher was configured.
* **Operational deployment.** The existing research installation uses unpublished GPU functionality. Public CPU compatibility provides no migration authorization. Preserve it and use [the independent migration and rollback plan](MIGRATION_GUIDE.md).

## Scope

The [trust model](TRUST_MODEL.md) excludes a hostile local account. Real providers, physical accelerators, hard process containment, truly blinded evaluation, model-driven sessions and operating systems outside the Linux matrix remain unverified. The copy-only archive, four-policy benchmark and optional [AnTT probe](docs/validation/antt-protocol.md) are experimental. The latter is outside release gates. No proof of the controller, performance gain, semantic novelty detector, competition effect or agent-productivity improvement is supported. See [the roadmap](RELEASE_ROADMAP.md) for the evidence needed next.
