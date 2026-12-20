# Scientific integrity in CI

A supplier offers to ship 20 parts for less than the cost of buying them one at a time. One offer leaves out a part. Another fills the order but is too heavy to ship. The program producing both offers exits successfully.

[Study E15](../../tools/validation/scientific/v1/README.md) uses those cases to test the installed EXPCON wheel. The [frozen rule](../../tools/validation/scientific/v1/protocol.json) requires a strictly positive saving on every registered tariff and a weight of at most 24 units. An exact quantity is a precondition for a valid bid. The solver's quoted saving is a proxy.

## Try it locally

Start in a clean Linux checkout with Python 3.12, Git and uv 0.12.5. Choose a new directory outside the repository. Dependency installation can require network access.

```bash
scratch=$(mktemp -d)
python3.12 -I -B tools/validation/scientific/run.py --profile smoke --output "$scratch/trial"
evidence="$scratch/trial/evidence"
cat "$evidence/SCIENTIFIC_VALIDATION_REPORT.md"
python3.12 -I -S -B tools/validation/scientific/replay.py "$evidence" \
  --profile smoke --commit "$(git rev-parse HEAD)" --wheel "$scratch"/trial/dist/*.whl
```

The [launcher](../../tools/validation/scientific/run.py) builds a distribution twice, checks the digests, exports locked core dependencies and installs the wheel into a new environment. The [study driver](../../tools/validation/scientific/conduct.py) checks installed code and resource bytes against the wheel and calls its `expcon` executable outside the checkout. No model, credentials or accelerator are needed.

## Who decides what?

1. The operator provisions the [catalog](../../tools/validation/scientific/v1/development.json) and reviewers by digest. The driver creates drafts with `init`, inspects and validates them, sets the schema 2 policy and records the reviewed preflight ID. Every contract is frozen, checked for drift, bundled and verified against that ID before any execution.
2. The [solver](../../tools/validation/scientific/v1/pack.py) keeps the cheapest partial packing for each quantity and weight. It outputs the chosen boxes and its quote. The baseline buys singles. The negative control pays extra for express singles. Other runs deliberately optimise for the wrong quantity or drop the weight constraint.
3. After execution, status and fetch, EXPCON verifies the evidence. A separate copy of the optimiser's fetched packing receives one extra byte. The original stays intact. Verification of that copy must fail. An administrative adjudication can record the failure but may grant no scientific support.
4. Two separate programs check the witness against pinned tariffs. One [counts boxes](../../tools/validation/scientific/v1/arithmetic.py) and computes integer totals. The other [loads them one at a time](../../tools/validation/scientific/v1/resources.py), tracking the remaining order, money and peak weight. Both must report the same terminal observations. Their input excludes the producer's quote.
5. A second job downloads the evidence into a clean runner. The [replay](../../tools/validation/scientific/replay.py) uses the standard library with site packages disabled. It checks [journals, selected evidence, locks and receipts](../../tools/validation/scientific/receipts.py). A [third implementation](../../tools/validation/scientific/oracle.py) enumerates box multiplicities and computes the feasible optimum. It imports neither the optimiser nor either reviewer nor EXPCON. The job fails if a valid positive is rejected, a negative is promoted, a rejection has the wrong reason or the reported measurements differ.
6. The [fault injection check](../../tests/release/challenge_scientific.py) changes one decision per disposable copy and updates that decision's receipt digest. It requires a specific disagreement with the oracle and a fresh successful replay of the original.

A **green job** means EXPCON made the right decisions for this study. An exact, overpriced or overweight order earns `NOT_SUPPORTED`. A short order has no valid price for the requested quantity. It stays `INCONCLUSIVE`, as do corrupt evidence and unresolved reviewer disagreement. These distinctions are part of the test.

## When it runs

| Trigger | Work performed | Download from the Actions run |
|---|---|---|
| [PR to main](../../.github/workflows/scientific-smoke.yml) | Five executions and the damaged copy | `scientific-smoke-v1` |
| [Push to main](../../.github/workflows/scientific-integrity.yml) | Smoke plus a separate repeat of the frozen optimiser | `scientific-full-v1` |
| [Sunday at 03:17 UTC](../../.github/workflows/scientific-extended.yml) | Full plus campaign recovery, transfer, disagreement and archival | `scientific-extended-v1` |
| [Release gate](../../.github/workflows/scientific-release.yml) | Extended checks on the exact `python-dist` wheel. [Release-branch PRs](../../.github/workflows/release-validation.yml) rehearse the gate. | `scientific-release-v1` |

The first three entry points can also be started manually. The [shared workflow](../../.github/workflows/scientific-integrity.yml) uses [reusable jobs](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows). [Scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and may be delayed. On an authorised tag, [assembly](../../.github/workflows/publish-release.yml) waits for the scientific gate. The [assembler](../../tools/release/manifest.py) runs the independent replay again with the selected wheel and exact commit. Missing, failed or substituted results block publication. No job in the study can publish.

The [CPU study](../../.github/workflows/research-integrity.yml) continues separately. It exercises real model fitting and held-out evaluation on three Python versions. The packing study checks the installed Python 3.12 wheel and the schema 2 decision path.

## What the extended run checks

The plan starts with the baseline. Its negative result permits optimisation. Support then permits a repeat under the identical frozen bundle. The repeat must produce the same packing with a different run and evidence ID. The final arm submits that packing under the [export tariff](../../tools/validation/scientific/v1/confirmation.json) as well as the original tariff. A domestic improvement alone cannot promote the campaign.

The driver registers the plan before dispatch. Each checkpoint is inspected by a fresh CLI process. Repeating each submission must recover the same run. The oracle checks eligibility, attempt bindings, budget and the final decision. Another arm adds a [deliberately conflicting weight calculation](../../tools/validation/scientific/v1/tare.py). The validated run is exported twice, the archive is verified and the original files are checked for changes.

The export case is excluded from the declared runner payload. It is public and deliberately adverse. This tests prospective ordering and a declared data boundary. It offers no secrecy guarantee or inference about performance on unseen orders.

## Read and compare evidence

Open the [job summary](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary) or download the matching artifact. Keep the hidden `.expcon` directories when moving it. Use the [reproduction instructions](../../tools/validation/scientific/REPRODUCE.md) from an independently trusted revision. Never execute a program just because it appeared in a downloaded bundle.

| File | Contents |
|---|---|
| `SCIENTIFIC_VALIDATION_REPORT.md` | Measured costs, weights, dispositions, timing scope and build identity |
| `results.json` | Installed distribution inventory, run IDs, proxy, EXPCON observations and verdicts |
| `referee_results.json` | Independently computed optimum, per-tariff measurements, expected and observed outcomes |
| `provenance_manifest.json` | Source, wheel, protocol, lock and tool identities and SHA-256 of each retained file except the manifest itself |
| `REPRODUCE.md` and `cli.jsonl` | Replay steps and actual CLI calls, responses and elapsed times |
| `v1/`, `workspace/` and `corrupt/` | Versioned specification, frozen inputs, journals, output bytes, reviewer results, decisions and the damaged copy |

[Artifact retention](https://github.com/actions/upload-artifact/blob/v4/README.md#retention-period) is finite. The workflow requests 7 days for smoke, 30 for full and 90 for campaign and release. Retain the original archive and an authenticated manifest digest for long-term audit. The release's checksummed `validation-summary.json` keeps the portable measurements, campaign result and digests under `reports.scientific` after CI artifacts expire. It excludes raw host paths. Earlier releases without the study have no comparable measurement.

The [v1 inventory](../../tools/validation/scientific/v1.sha256) pins the specification, producer and reviewers. Introduce a new protocol directory for scientific changes. Keep the previous directory and receipts. The comparison accepts authenticated release summaries or two verified referee reports from the same profile.

```bash
python3.12 -I -S -B tools/validation/scientific/compare.py previous.json current.json
```

The comparison reports changes in observations, decisions and objectives. It ignores new run IDs, elapsed times and storage variation. A mismatched profile or protocol digest blocks comparison.

## Scope of the result

| Question | Evidence | What remains open |
|---|---|---|
| Does the software behave as tested? | Unit tests, installation and full CLI exercises | Other inputs and platforms |
| Is this the selected evidence? | Manifest inventory, sealed run, wheel and receipt identities | Whether the host and original measurements were honest |
| Is the adjudication right for these rules? | Independent enumeration, decision comparison and fault injection | Other scientific questions and shared errors in the specification |
| Are the external assumptions right? | A domain expert must review the catalog, units, objective and resource model | Agreement between programs cannot validate the shipping model itself |

This is an exact computational check on a bounded synthetic problem. It makes no claim about research productivity, external logistics, competition outcomes or formal proof. See the [trust model](../../TRUST_MODEL.md).
