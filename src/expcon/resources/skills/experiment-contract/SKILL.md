---
name: experiment-contract
description: Operate EXPCON experiments and campaigns with frozen criteria, independent verification and recoverable research history.
metadata:
  skill_version: 0.3.0rc1
  minimum_expcon_version: 0.3.0rc1
  supported_contract_schema: [1, 2]
  tool_schema: expcon-tools-v2
  campaign_schema: 1
  backend_playbooks: [local, kaggle, colab, tinker]
---

# Experiment Contract

Use EXPCON to identify and freeze experiments, enforce execution policy, record
artifacts, verify evidence and adjudicate registered rules. The agent proposes
and interprets. A provider executes only the approved workload.

An out-of-memory failure, missing data, unavailable model revision or unsupported
backend calls for a recorded failure or block. Preserve the frozen version and
propose any scientific change as an explicit successor for authorization.

## Procedure

Discover the local protocol with `expcon doctor --json` or `expcon_doctor`.
Read [campaigns.md](references/campaigns.md) before schema 2 review, campaign
registration, prior-result searches or recovery. A proposal never decides its
own scientific verdict. Recheck eligibility from the controller after restart.

Before an experiment operation, use machine-readable control state.

```bash
expcon inspect <experiment> --json
expcon validate <experiment> --json
```

For a DRAFT, you may implement code, repair non-scientific bugs, run tests,
propose parameters, and update the draft contract. Freeze only after validation.

```bash
expcon preflight <experiment> --json
expcon freeze <experiment> --expect <reviewed_bundle_id>
```

For a FROZEN experiment, run `expcon diff <experiment> --json` before bundling
or dispatch. If it reports divergence, do not repair or execute that version.
Propose a successor with its explicit scientific deviation.

For a clean frozen experiment, follow this sequence.

```bash
expcon bundle <experiment>
expcon verify-bundle <bundle> --expect <reviewed_bundle_id>
expcon run <experiment> --backend <backend>
expcon status <run> --json
expcon fetch <run>
expcon artifacts <run> --json
expcon verify <run>
expcon review <run> --json
expcon adjudicate <run>
expcon result <run> --json
```

Discover installed capability with `expcon doctor --json`. Also use `expcon kaggle doctor --json`, `expcon colab doctor --json`, or
`expcon tinker doctor --json` when relevant.
Treat tool JSON as authoritative. Do not overwrite `status`, `reason`,
capabilities, or blocking conditions with agent judgment.

Declare the total local stage budget as `execution.max_runtime_seconds`
before freeze. Omit it for the 300-second per-stage default. For an authorized
local stop, use `expcon stop RUN_ID --json` or `experiment_stop` and check
status until the worker confirms its outcome. Keep partial output separate
from admissible evidence. A stop request never establishes success.

## Permissions and routing

After freeze, you may inspect, diff, dispatch, monitor, fetch, verify, analyse,
adjudicate, and propose a successor. You must not modify scientific parameters,
datasets, split, model, evaluation, or acceptance criteria.

Read [lifecycle.md](references/lifecycle.md) for state meaning,
[scientific-vs-operational.md](references/scientific-vs-operational.md) for
identity boundaries, and [artifacts-and-evidence.md](references/artifacts-and-evidence.md)
before interpreting results. Read [backends.md](references/backends.md), then
the selected backend playbook from [local.md](references/local.md),
[kaggle.md](references/kaggle.md), [colab.md](references/colab.md), or
[tinker.md](references/tinker.md).

Prefer Expcon CLI over raw provider calls. Direct provider API/CLI use is limited
to explicit diagnostics and must never mutate Expcon state or bypass its checks.
Never place credentials in contracts, bundles, evidence, events, logs, or agent
messages.
