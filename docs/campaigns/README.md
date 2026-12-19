# Conditional research campaigns

A campaign is a registered set of local, reviewed experiments. It can enforce a run count and prerequisites. It cannot discover a mechanism, infer semantic novelty or allocate a device. The caller chooses among the eligible arms.

## Run the example

```bash
uv sync --locked --group dev --python 3.12
scratch=$(mktemp -d)
uv run --no-sync python tools/validation/campaign_example.py "$scratch/study"
controller=$(uv run --no-sync python -c 'import sys; print(sys.prefix + "/bin/expcon")')
(cd "$scratch/study" && "$controller" campaign inspect route_study --json && "$controller" prior --family routes --json)
```

The [script](../../tools/validation/campaign_example.py) creates approved disposable contracts and a concrete `plan.json`. The direct route is valid but cannot improve on itself. Its NOT_SUPPORTED verdict opens the intervention. The intervention's SUPPORTED verdict opens an explicit replication of the same design. The joint objective requires both successes. [Recorded checkpoints and comparisons](../validation/campaign-example.json) show CONTINUE, CONTINUE, PROMOTE. The replication has a new run ID. A new controller instance reconstructs eligibility at each step.

## Register another study

1. Keep the opening state and obtain its content digest with the controller's canonical hashing function. The plan stores the reference. The operator must preserve the underlying opening bytes. Review `expcon prior --experiment REF --json` and relevant family history. Name the proposed mechanism, changed variable, previous failures and discriminating observation.
2. Inspect and validate each schema 2 experiment, freeze the reviewed candidates and verify each bundle. Prepare [campaign-v1](../../src/expcon/resources/schemas/campaign-v1.json) with `id`, `schema_version: 1`, `opening_reference`, `max_runs`, `objective` and `arms`. An arm names its ID, experiment reference, family and optional workspace input bindings. Use `requires` to match exact prior SUPPORTED, NOT_SUPPORTED or QUARANTINED outcomes. A `control` or `replicate_of` must have a valid positive or negative decision. Add a specific condition when direction matters.
3. Call `expcon campaign prepare plan.json --json`. Review the graph, scientific hashes, claims, rules, bundles, reference, budget and objective. Pass the exact returned `plan_id` to `expcon campaign register plan.json --expect PLAN_ID --json`. Changed inputs to plan identity require new review. Registration cannot overwrite a different plan under the same name.
4. Use `expcon campaign inspect ID --json`. Validate the target and start one listed arm with `expcon campaign run ID ARM --json`. The command executes that arm synchronously. Other clients may execute independent eligible arms. Admission reserves an attempt first under a lock. Reusing the arm returns its run reference. The budget counts reservations including failed and cancelled attempts. Separate standalone runs do not fulfill the plan.
5. Inspect status, fetch completed results, verify, review and adjudicate each run via the normal lifecycle. Revalidate before each operation. Then `expcon campaign checkpoint ID --json` stores a content-addressed brief. On resuming, inspect the live campaign and compare with the checkpoint. The fresh view recalculates integrity from the retained run records.

## Read the decision

| Decision | Consequence |
|---|---|
| CONTINUE | At least one eligible arm and available budget. Only listed arms may be started. |
| AWAIT_RESULTS | Resolve pending runs before closing the objective or making further progress. |
| BLOCKED | An attempt or evidence is unknown or invalid. Preserve the reservation and reconcile the actual run. Never infer that it did not start. |
| STOP_BUDGET | No remaining attempts and the objective was not achieved. |
| STOP_EXHAUSTED | No admissible continuation remains. |
| PROMOTE | Every objective arm currently has support. The brief names the closing runs. Scope is exactly the registered objective and evidence. |

The [implementation](../../src/expcon/campaign.py) rejects cycles, missing edges and unmarked repeated designs within a plan of up to 256 arms. A replica must have the same design. Changes to prose, seeds or declared scientific parameters can change that digest. `prior` also returns exact statement matches or declared fingerprint relationships. None is proof of novelty. Budget changes or new interventions belong in a separately approved plan. There is no automatic retry of an ambiguous reservation.

## Archive without pruning

For a current adjudication use `expcon archive RUN_ID --json`, retain the returned archive ID in a protected external record, then `expcon verify-archive ARCHIVE_ID --json`. The [experimental exporter](../../src/expcon/evidence/archive.py) copies selected evidence, inputs, bundle, journal, selected reports and applicable checker, fixture and campaign materials. The local manifest records paths, sizes and content hashes. Repeated payloads use one stored object. Originals remain in place. A current archive is neither a complete workspace backup nor a replacement for its trust anchors.

Retain decisive and negative records, identities and provenance together. Set retention and access policy outside this feature. Preserve the original workspace until an independent restoration process is demonstrated. The copy costs extra space, may include sensitive inputs and provides no automatic deletion or archival restore.
