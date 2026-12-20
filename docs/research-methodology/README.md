# Designing a falsifiable campaign

## Start with a decision

Describe an intervention, its mechanism, the reference and a result that would end the investigation. Search `prior` and record which negative observations constrain the proposal. A new label, another seed and a change of mechanism have different implications. Keep replication explicit. State a stop budget in advance and identify any recovery action allowed after a failed check.

Use a primary metric for the terminal objective. Name separate feasibility gates, proxy values and control arms. A gate such as feasibility is necessary even when a proxy improves. Register the expected direction, threshold and units. Require an independent implementation to derive the measurements from a witness. Verify at least one valid negative, malformed case and disagreement before trusting a positive.

## Separate development from confirmation

| Study label | Minimum interpretation |
|---|---|
| exploratory | Findings may suggest a new question. They carry no independent confirmation by themselves. |
| retrospective | A fixed check on previously available material. Record prior exposure and any changes selected from observed results. |
| prospective | Freeze the protocol and evaluation references before measuring. Schema 2 requires a confirmation case map. The label cannot establish chronology or secrecy. |

Have a custodian generate and pin the partitions. Compare stable case IDs and canonical case content across them. The controller also checks exact file digests in declared input bindings, source material and relevant local trees. See [review policy](../../src/expcon/verification/policy.py) and [tests](../../tests/research/test_verification.py). Altered encoding, subsets, statistical dependence, pretraining exposure and previous exploration require other controls. Hidden fixtures on the same host as unrestricted code are not truly blind. For causal claims register the assignment, eligibility, masking, opening and unblinding process externally. Preserve the protocol, draw and original identities. Use an independently administered confirmation run where feasible.

For schema 2 the exact-file check covers the [v3 execution payload](../../src/expcon/bundle/bundle.py), including declared configuration files or the default nested `configs/` tree, the dependency lock, runner and included sources. It also covers observed local dataset files and declared dataset digests. Each `data.datasets` entry can describe an external source or declare an experiment-relative regular file using `path` and an optional lowercase `sha256`. A missing local file or mismatched pin stops validation. An external name alone cannot attest bytes. Use explicit invocation inputs for files or directories that need to be staged for execution. Validate again after changing any draft input. The [admission controls](../../tests/research/test_admission.py) cover renamed copies at each boundary.

## Define a world by its interface

Keep the generator, simulator and oracle in versioned domain packages. Declare environment identity, synthetic or real origin, version and fixture IDs under data. Include state, action, constraints, objective, generator settings and seed in scientific parameters or pinned input material. A checker should recompute feasibility, objective and any known bound without calling the producer. Define the bounded domain precisely if using enumeration. These conventions describe an environment. EXPCON does not implement its semantics.

In [the public example](../validation/README.md), state is the current vertex and accumulated cost, an action follows an existing forward edge, terminal state is vertex 5, and the oracle checks all legal paths on a fixed tiny graph. In the [E12 benchmark](../validation/benchmark.md), a legal improvement suffices. In the demo, optimality is a separate gate. A transfer claim needs a distinct target fixture and criterion, with an explicit comparison to the source environment. Neither synthetic test demonstrates real-world transfer.

## Report at the right level

Account for every registered unit, including stopped attempts and zero discoveries. Use the randomization unit for uncertainty. Report controller and workload costs separately. For a claim about models, match model revision, thinking effort, tool access, token budget, information and seeds. E12 fixes a deterministic proposer and measures the controller only. The [validation protocol](../../VALIDATION_CAMPAIGN.md) and [report](../../VALIDATION_REPORT.md) show what follows from this narrower design.
