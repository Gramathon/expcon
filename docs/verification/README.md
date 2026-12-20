# Independent verification

## Choose the contract boundary

[Schema 1](../../src/expcon/resources/schemas/experiment-v1.json) preserves the producer-metric workflow. A producer writing the wrong number can still satisfy a v1 metric rule. [Schema 2](../../src/expcon/resources/schemas/experiment-v2.json) requires a review policy. Its admissible observations come exclusively from the provisioned checks. Use the latter when an artifact can be checked independently. For the complete generated example inspect `experiments/detour/EXPERIMENT.yaml` after the [demo](../validation/README.md) or read [route_contract](../../src/expcon/demo.py).

The operator reviews the checker separately from the producer, then provisions its bytes and any case maps in the research workspace.

```bash
expcon verifier install reviewed-check.py --id reference --version v1 --json
expcon verifier fixture cases.json --json
```

Record the returned SHA-256 values in the draft before preflight. A case map is a nonempty JSON object keyed by stable case IDs. Entries may contain a graph, a known bound or another input specific to a domain. The controller checks the reference against the trusted store on use. Reinstalling different bytes under the same ID and version fails. Use a new version, review it and propose an explicitly authorized successor if frozen science changes.

Here is an illustrative evaluation section. Replace the placeholders with the exact operator receipts, make `route.json` a required output and ensure checker inputs and parameters match the chosen implementations.

```yaml
evaluation:
  primary_metric: saving
  acceptance:
    all:
      - {metric: saving, operator: ">", threshold: 0}
      - {metric: optimal, operator: "==", threshold: 1}
  review:
    protocol: expcon-review-v1
    policy: unanimous
    study: exploratory
    evidence_kind: exact_witness
    artifacts: [route.json]
    proxies: [estimated_saving]
    gates: [optimal]
    fixtures:
      - {id: graph, partition: development, sha256: "<case-map-digest>"}
    verifiers:
      - {id: reference, version: v1, sha256: "<first-program-digest>"}
      - id: alternate
        version: v1
        sha256: "<second-program-digest>"
        timeout_seconds: 5
```

One through eight verifiers are allowed. IDs and program digests must be distinct. Add `requires: [reference]` to the second checker only if it should wait for the first to accept. A dependency controls execution order. Each checker receives the same input and never takes another's verdict as its observation. Unknown or cyclic dependencies block admission. Distinct files can still share a mistake or author. Seek separately derived algorithms, independent fixtures and negative controls.

## Protocol

The [engine](../../src/expcon/verification/engine.py) loads the exact pinned bytes, copies each trusted Python checker to a fresh working directory, starts the controller interpreter with `-I -S -B` and an empty explicit environment, and supplies one canonical JSON request on stdin. Keys are `protocol`, `artifacts` (parsed required JSON by relative name), `fixtures` (by ID, each with `partition` and `cases`) and `parameters` (the frozen scientific parameters). The policy selects 1–16 required artifacts and up to 16 fixtures. Each selected program, fixture and artifact is limited to 4 MiB. Duplicate JSON names and nonfinite numbers fail closed. Standard-library programs are the tested path.

Exit zero and emit exactly one JSON object on stdout. Use a short uppercase rejection code for an invalid witness. For a **valid** observation below the threshold, return the actual measurement with ACCEPT so that the controller can record NOT_SUPPORTED.

```json
{"protocol":"expcon-review-v1","decision":"ACCEPT","observations":{"saving":8,"optimal":1}}
```

```json
{"protocol":"expcon-review-v1","decision":"REJECT","reason":"NO_SUCH_PATH"}
```

Responses are checked against 64 KiB after execution. Checker timeout defaults to five seconds each and can be set from one through thirty. Neither bound is a disk quota or process sandbox. The function requires complete finite numeric observations, including the terminal metric and every gate. It compares the entire canonical observation map exactly. Integer 1 and floating point 1.0 disagree. Decide units and rounding in advance. The [predicate language](../../src/expcon/adjudication/acceptance.py) accepts numeric `>`, `>=`, `<`, `<=`, `==` and nonempty `all`. Use simple flat observation names in schema 2. Proxies are excluded from the rule.

After successful fetch and verification, `expcon review RUN_ID --json` records an independent receipt. `expcon adjudicate RUN_ID --json` also performs review when required. A retained review is reused. Rejection, disagreement, missing observations, a failed prerequisite, invalid JSON or timeout withholds support. Check the reasons and per-clause observations under `details.review`. A quarantined attempt remains quarantined on retry. `expcon result RUN_ID --json` rechecks the selected references. Check `adjudication_current` before interpreting a stored decision.

## Evidence strength and proof tools

| Kind | What must be checked | Claim boundary |
|---|---|---|
| Empirical | Replay a measurement on a defined sample and retained environment | That sample and procedure, with explicit uncertainty |
| Bounded exhaustive | State the finite domain, enumerate it completely and check each case | Only the declared finite domain |
| Exact witness | Recompute feasibility and value from a supplied witness | A witness alone establishes no global optimum. The demo checks optimality separately. |
| Formal proof | Bind a precise statement to a checked proof term or certificate and stated assumptions | No formal-proof mode in this candidate |

The first three are declarations supplied by the experimenter. EXPCON cannot establish that a verifier really exhausts a domain. A generic future proof receipt would need the exact natural-language claim and formal statement digests, specification version, domain and translation, proof bytes, checker executable, toolchain and library identities, flags, checked result, assumptions, axioms, trusted computing base, dependencies and the relationship to the measured executable or artifact. A trusted operator would have to replay the checker on those exact bytes and reject unsupported axioms, missing dependencies and mismatched statements.

In the optional [E14 experiment](../validation/antt.md), the reviewer rechecked a tiny AnTT proof with both kernels and matched its statement and bytes. Two true equations shared one theorem name. Only one was registered. The controller recorded whether the artifact passed the registered check. Route feasibility and optimality require other evidence.

The [Rattle zlib demo](../validation/rattle-zlib.md) tests a separate boundary. A program's specification can guarantee a round trip while the compressed output still takes more space. The review policy requires an intact stream before it admits a byte count. The frozen rule compares that count with the input size. Both recorded and live runs declare empirical evidence.

Lean checking, SAT certificates, SMT proof replay and verified compiler toolchains have different trust boundaries. A solver exit code, a successful test, and an exact numerical witness each have narrower meanings. [Related work](../../RELATED_WORK.md) explains these distinctions and the experimental status of Rattle and AnTT. No proof tool is required to run EXPCON. See [controls](../../tests/research/test_verification.py) and [trust assumptions](../../TRUST_MODEL.md).
