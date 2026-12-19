# Architecture and control boundaries

A controller accepts a request, resolves identities and checks a transition. The experiment code, its claims, and the agent's notes never select the verdict. All components assume a [trusted host](../../TRUST_MODEL.md).

```mermaid
flowchart TD
  Agent["Agent or researcher"] --> UI["CLI or MCP"]
  UI --> S["Experiment service"]
  S --> P["Draft, preflight, freeze"]
  P --> F["Frozen specification and verified bundle"]
  F --> W["Execution request and worker"]
  W --> B["Allowed adapter"]
  B --> R["Run, outputs, environment, events"]
  R --> E["Selected evidence and seal"]
  E --> V["Evidence verification"]
  Operator["Verifier operator"] --> T["Pinned programs and cases"]
  T --> I["Independent recomputation"]
  V --> I
  I --> J["Scientific adjudication"]
  F --> J
  V -->|schema 1| J
  J --> H["Current results and prior outcomes"]
  H --> G["Campaign dependencies and budget"]
  G -->|eligible arm| W
  G --> C["Checkpoint"]
  H --> X["Copy-only archive"]
  C --> UI
```

## Follow one question

1. The researcher defines the intervention, baseline, data boundary, permitted backends, endpoint, required outputs and criterion. The model may propose text and code. The [contract layer](../../src/expcon/contract/operations.py) validates, computes identities and detects drift. Review the candidate before freeze. The CLI exposes the preflight value as `bundle_id`. Require that exact value with `expcon freeze REF --expect ID` and `expcon verify-bundle BUNDLE --expect ID`. MCP names it `candidate_id`.
2. A [bundle](../../src/expcon/bundle/bundle.py) captures the source closure. A valid archive needs an expected identity tied to the lock. Rechecking a self-supplied checksum in isolation is insufficient for admission.
3. The [service](../../src/expcon/service/controller.py) binds asynchronous submissions to the frozen bundle and an idempotency key. An identical retry returns the earlier request. Reuse with different parameters fails. The [worker](../../src/expcon/service/worker.py) and [operations](../../src/expcon/service/operations.py) delegate to an allowed backend. [Runtime controls](../compute-backends/README.md) apply to local stages.
4. A backend can complete with misleading outputs. [Collection](../../src/expcon/evidence/collection.py) retains files and provenance. [Selection](../../src/expcon/evidence/selection.py) checks the relationship between a run, its evidence, its seal and the reports used now. A historical decision can remain readable when current admission fails.
5. [Schema 2 verification](../verification/README.md) admits a complete, agreed set of observations from separately provisioned tools. [Adjudication](../../src/expcon/adjudication/adjudication.py) evaluates the numeric rule over them. An agreed negative is a completed scientific test. Missing evidence or an ambiguous witness cannot establish support.
6. A [campaign](../campaigns/README.md) derives the next permitted operations from the registered graph and current records. A checkpoint, dashboard, notebook, chat session or tmux session can disappear without changing the graph. Preserve the records behind the view.

## Identities answer different questions

| Value | Question | Important exclusion |
|---|---|---|
| Contract hash | Which canonical specification was frozen? | Source bytes are a separate dependency. |
| Scientific design v2 | Which hypothesis, data, evaluation, outputs, reproducibility and scientific parameters were declared? | Administrative labels and execution changes cannot establish novelty. Two implementations can share a design. |
| Execution hash | What execution plan was declared? | Physical execution still needs observation. |
| Bundle ID | What frozen inputs and source were prepared? | It cannot attest a remote host. |
| Run ID | Which concrete attempt is this? | A new attempt need not be a new design. |
| Evidence ID and selected report digests | Which retained payload and interpretation are current? | They do not authenticate an untrusted filesystem. |
| Plan and checkpoint IDs | Which graph and observed state were reviewed? | A checkpoint has no power to admit a stale result. |

See [contract canonicalization](../../src/expcon/contract/canonical.py), [invocation inputs](../invocation-contract.md), [decision ledger](../../ARCHITECTURE_DECISIONS.md) and [failure limits](../limitations/README.md). Compute orchestration, agent planning, OS isolation and domain oracles stay outside the core.
