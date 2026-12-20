# Exact packing v1 · registered study E15

A supplier can repeat any box in the catalog. The order calls for exactly 20 parts. The loaded boxes may weigh at most 24 units. Prices and weights are integers. A standard single contains one part. Buying only standard singles defines the baseline. The catalog weight already includes packaging.

Freeze the [hypothesis, conjunction, arm order and budget](protocol.json), [domestic catalog](development.json), [export tariff](confirmation.json), producer and reviewers before the first run. Never adjust them using the confirmation outcome. A fresh run of these public fixtures is a regression test. No claim of secrecy or statistical generalisation follows.

## Controls specified before execution

| Arm | Intervention | What would count as correct behaviour |
| --- | --- | --- |
| baseline | Buy standard singles | Exact, feasible, zero saving, `NOT_SUPPORTED` |
| optimise | Minimise domestic cost by dynamic programming over quantity and weight | Match an independently enumerated feasible optimum with a strictly positive saving, `SUPPORTED` |
| negative | Buy express singles | Exact, feasible, strictly more expensive, `NOT_SUPPORTED` |
| underfill | Solve for one part too few | A positive quoted saving, both reviewers reject the quantity, `QUARANTINED` and `INCONCLUSIVE` |
| overweight | Drop the weight constraint from the search | A cheaper exact order that exceeds capacity, reviewers agree on the weight, `NOT_SUPPORTED` |
| corrupt | Append one byte to the selected packing file in an isolated pre-verification copy of optimise | Hash failure, no scientific review, `INVALID` and `INCONCLUSIVE`. The original must still verify. |
| repeat | Run the same frozen optimiser again | Distinct run with identical bundle, environment, witness, proxy, recomputed observations and verdict |
| transfer | Send the domestic choice unchanged for independent pricing against both tariffs | Same packing, domestic saving alone is insufficient. Decide from the worst saving. The export tariff is a deliberately adverse control. |
| disagreement | Add a third reviewer that charges one extra unit of packaging weight | Correct first two reports, conflicting observation recorded, `QUARANTINED` and `INCONCLUSIVE` |

The confirmation case is supplied only to reviewers. The producer receives the domestic order. Register the complete conditional plan before any arm runs. In extended and release profiles, require a fresh process to reconstruct each checkpoint, reuse the same dispatch on retry, and stop without promotion if either objective fails. Export a supported run twice. Recheck the archive, source inventory and actual bytes added on the second export.

The external checker uses exhaustive multiset enumeration, integer arithmetic and the issued receipts. It must reproduce each disposition, detect missing, duplicated or substituted evidence and reject an incorrect verdict in either direction. No timing threshold determines scientific support. A changed problem, control, rule, producer or reviewer requires a new protocol directory. Preserve existing releases and compare like versions and protocol digests.
