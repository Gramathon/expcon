# Release roadmap

The candidate is deliberately scoped to trusted Linux research workspaces. [Decisions](ARCHITECTURE_DECISIONS.md) give the observed need, alternatives and control for each change. [Readiness](RELEASE_READINESS.md) is the release decision.

| Milestone | Evidence required to exit | Decision owner or dependency |
|---|---|---|
| Establish the baseline | Published commit and artifact verification, separate clean worktree, offline suite, sanitized operational comparison | [Baseline audit](BASELINE_AUDIT.md) and [lessons](SANTA_RESEARCH_LESSONS.md) |
| Admit reviewed results | Preserve v1 identities, reject tampering and premature promotion, enforce checker pins, terminal metrics and independent review | Controller tests E01–E03, E06–E07 |
| Recover a campaign | One attempt per registered arm, explicit replicas, current results, conditional stop and recovery after client loss | E04–E05 and E08 |
| Limit local experiments | Frozen total stage time, observed manual stop, group cleanup and non-promotion of partial results | [E13](docs/validation/runtime-amendment.md) |
| Validate change and cost | Installed CLI and clients, CPU control, repeated builds, matched controller comparison, independent replay, package and migration checks | [E09–E12 and report](VALIDATION_REPORT.md) |
| Publish an RC | Maintainer review of the exact revision, hosted Linux matrix and release rules, approved GitHub tag operation, verified provenance and package checksums | Requires explicit authorization. No publication from local validation. |
| Decide on stable 0.3.0 | Review RC use in new disposable workspaces, investigate regressions, resolve any incompatible contract behavior, refresh versioned artifacts and rerun all gates | Maintainers decide on a new reviewed revision. No automatic promotion. |

## Experiments and open questions

- Archive export is experimental. Test restoration from independent storage and record both allocated blocks and logical bytes before considering retention automation.
- The [AnTT probe](docs/validation/antt.md) caught substitution on a fixed theorem. Require independent review of a second specification and toolchain, including trust assumptions and negative controls, before proposing a general interface.
- Benchmark generalization needs new fixtures and fresh registration. A model study must control model revision, budget, effort, tools, randomization, starting information and blind scoring. The present comparison measured fixed controllers.
- Consider read-only integrations for existing tracking, scheduler and provenance systems after a round-trip test preserves negative evidence and decision authority. [Related work](RELATED_WORK.md) identifies candidate boundaries.
- Private GPU or remote deployment requires separately authorized compatibility work, matched hardware measurements and trustworthy receipts. The working research installation remains separate. [Rollback](MIGRATION_GUIDE.md) stays available.

Automated semantic blacklisting, a new optimization agent, a compute scheduler and a proof kernel have no demonstrated requirement in this release. Resolve the distribution name and ownership before any PyPI plan.
