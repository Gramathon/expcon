# E14 · Experimental AnTT verification adapter

**Registered separately on 19 December 2026, after E12 and E13.** An additional question concerns the feasibility of checking one small formal artifact with the AnTT tools in [Anthropic's Rattle project](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt). This protocol precedes checking the candidate artifacts. Building the pinned upstream tools and reading the language and kernel guides are preparation. This is an optional engineering experiment, independent of the E12 population and of package installation. No compiler-correctness, security, speed or general proof-assistant claim is at stake.

## Claim and expected boundary

Take the fixed [public demo](../../src/expcon/demo.py) path 0 → 2 → 3 → 4 → 5. Under its declared edge costs 1, 2, 2 and 2, the total plus the claimed saving 8 equals the direct cost 15. Check **only** the closed arithmetic equality `((1 + 2) + 2) + 2 + 8 = 15` in a self-contained unary natural number encoding with no imported libraries, optional native extensions or additional axioms. The translation of edge costs remains a human-reviewed assumption. A proof of this arithmetic alone establishes neither membership in the graph, minimality, validity of arbitrary paths, nor correctness of EXPCON or a compiled program.

## Prediction and falsifiers

Pin the AnTT source revision above and its locked build. Record both executable digests and the exact project, specification, expected theorem and proof. Run one clean project and fresh cache per check. Ask the front end to check the project and require a successful named recheck with both kernels as documented in [the core checker guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/core-checker.md). Preserve the printed elaborated statement for examination. No hole allowance, optional axiom list or cache reuse. The two implementations share dependencies and are **not independent trust domains**.

| Input | Predicted observation | Admission |
|---|---|---|
| P · exact claim and completed proof | Front end and named recheck succeed. The printed statement matches the reviewed target. | Agree on the narrow checker-acceptance predicate. |
| N · saving 9 with direct cost 15 | The false equality fails type checking. Infrastructure failure is inconclusive. | Withhold support. |
| S · saving 9 with direct cost 16 | The substituted true theorem with the same name passes the tools. It differs from the frozen target. | Refuse the substituted claim. |
| H · an unfinished proof of the intended claim | The front end rejects the hole. | Withhold support. |

Also exercise a changed binary pin and absence of a checker as negative controls. Neither may cause a fallback to trusting the producer. A timeout, parse/setup failure or inability to inspect the intended statement cannot count as evidence of rejection of a false proposition.

## Procedure and reporting

Use fresh disposable local workspaces. A development smoke test may use unrelated tiny constants to check syntax and command output. Freeze all four EXPCON cases and identities before the measured sequence. Produce a JSON witness and apply a separately provisioned schema 2 reviewer that verifies checker identity, performs the checks and binds the target. The acceptance criterion is successful checking of the **registered** artifact. An additional direct tool run outside the controller must retain the type, results and control diagnostics. Store only sanitized outputs. Record the trusted computing base, executable identities, proof source, result, controls, limitations and any deviation. Keep failed observations. A comparison must never convert a changed statement or an unchecked string into support. No new formal-proof mode in the core and no release dependency on Rust.
