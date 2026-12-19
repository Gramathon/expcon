# Reproduce the public demonstration

The question is whether a proposed path is both cheaper than the direct edge and optimal. The six-node [graph and proposal sequence](../../src/expcon/demo.py) are public. The generator, proposer and policy use no competition data, model, API, accelerator or network service. Allow extra time to obtain dependencies on the first installation.

## From a checkout

On Linux run these commands in the repository root. Each demonstration needs a new workspace. A fresh controller virtual environment lets the demo bind the interpreter without replacing an existing workload installation.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv sync --locked --python 3.12 --no-dev
controller="$UV_PROJECT_ENVIRONMENT/bin/expcon"
"$controller" demo --workspace "$scratch/routes"
(cd "$scratch/routes" && "$controller" history --json && "$controller" prior --json)
python3 -I tools/validation/reproduce_demo.py "$scratch/routes"
```

For an [installed wheel](../INSTALLATION.md) the demo needs only `expcon demo --workspace NEW_PATH`. Use the matching checkout for the standalone reproduction program. `--json` on the demo returns full run and evidence references. Preserve the workspace and the controller environment while inspecting the runs.

## Follow the evidence

1. A scripted proposer records the claim for path 0 → 1 → 5. EXPCON validates, reviews candidate identity, freezes, checks drift and verifies the bundle before dispatch.
2. The [estimator](../../src/expcon/resources/examples/routes/producer.py) wrongly treats an absent edge as free. It reports a saving of 13 against a direct cost of 15. Execution completes and the returned files pass their integrity checks.
3. [Enumeration](../../src/expcon/resources/examples/routes/enumerate_paths.py) and [edge relaxation](../../src/expcon/resources/examples/routes/relax.py) independently reject the missing 1 → 5 hop. The claim is quarantined. It remains scientifically inconclusive.
4. The script is authorized to register one specified successor on rejection. It records the prior run ID and the changed route. The original is untouched. For 0 → 2 → 3 → 4 → 5, the cost is 1 + 2 + 2 + 2 = 7. Both checkers agree on saving 8 and optimality. Both frozen predicates pass.
5. Use `expcon result RUN_ID --json`, `expcon artifacts RUN_ID --json` and `expcon resources RUN_ID --json` in the demo directory. Inspect and validate the corresponding contract first. `history` includes proposals and interpretations. `prior` includes negative and quarantined outcomes.

[Recorded CLI output](demo-output.txt) comes from a Linux source install. Only the temporary parent path is replaced with `$scratch`. Run IDs, timings and some environment identities vary. [Recorded replay](demo-replay.json) comes from [a standard-library program](../../tools/validation/reproduce_demo.py) outside the package. It recomputes the optimum and observations against the fixed public graph and retained records. It cannot attest an untrusted host or demonstrate an independent laboratory replication. Repeat in another checkout and compare the scoped route values for stronger evidence.

The lifecycle, process execution, verification and stored outcomes are real. The proposer, intentional estimator defect and successor choice are scripted. The [architecture diagram](../architecture/README.md) shows the control boundaries.

## Further tests

* [Campaign example](../campaigns/README.md) follows a negative control through intervention and replication.
* [Restoring a copy](relocation.md) checks local evidence selection, CPU replay and 24 archive manifests.
* [Benchmark](benchmark.md) defines the four arms, process interruption, public traces, standalone replay and optional exploratory rerun. Run `python3 -B tools/validation/routes/replay.py docs/validation/confirmation --expect confirmation` in the checkout. Use the sibling `replication` directory with `--expect replication` for the later run.
* [Preregistration](../../VALIDATION_CAMPAIGN.md), [runtime amendment](runtime-amendment.md), [results](../../VALIDATION_REPORT.md) and [release gates](../RELEASING.md) have different scopes. A successful demonstration alone cannot authorize publication.
