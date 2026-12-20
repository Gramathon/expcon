# EXPCON trust model

## The claim the controller can make

On a trusted local host, given a reviewed frozen specification, a protected run store and trusted checker implementations, EXPCON can bind selected files to an admitted run and evaluate the registered numeric predicates. A positive verdict concerns that exact question, rule, input boundary and reviewer set. It does not establish that the question was useful, the benchmark was fair or a reported result will reproduce elsewhere.

| Dimension | Source of the statement | A successful check still leaves open |
|---|---|---|
| Execution | Observed backend completion, local process result and state transitions | Scientific success, correct inputs outside the declared closure |
| Contract | Retained contract, lock and execution identity checks | Policy relevance and completeness of declarations |
| Evidence | Inventory, required outputs, bundle, hashes and run-bound seal | Truthfulness of a producer or provider before collection |
| Independent review | Pinned implementations recompute observations from selected artifacts and case maps | Common errors, collusion, identical logic under different bytes |
| Scientific support | A deterministic comparison of the registered measurements and thresholds | External validity, causal interpretation and replication |
| Reproducibility | Separate runs, specified equivalence test and environment observations | Equivalence on unseen inputs, devices or software stacks |

These dimensions are reported separately. See [adjudication](src/expcon/adjudication/adjudication.py), [selection](src/expcon/evidence/selection.py) and [comparison](src/expcon/evidence/comparison.py).

## Scientific CI and external specifications

The [packing study](docs/validation/scientific-integrity.md) asks four questions. Do the software tests and installed commands work? Are the records still the ones selected at collection? Did the controller apply the registered rule correctly? Does that rule capture the right scientific objective?

The first three have executable checks. A second job reads the evidence as data and recomputes the bounded problem using an implementation separate from the solver and verifiers. A reviewer still has to answer the fourth question. For example, if the specification omits pallet weight, every program could agree while the shipment is infeasible in practice. The public tariff tests separation of declared inputs. It cannot prevent prior knowledge.

Review changes to the protocol, checker, build and workflow together. A PR can change all four. Treat candidate results and checksums as provisional until the revision and its provenance are independently trusted. The release assembler checks the exact wheel and replays the evidence again in a read-only job. The publish job receives sealed assets only.

## Actors and authority

* **Researcher or custodian** chooses the endpoint, confirms whether the plan is prospective, reviews fixtures and program bytes, grants tool capabilities and authorizes compute. The application cannot infer scientific independence from account names.
* **Agent** may propose hypotheses, author draft code and exercise exposed tools. An MCP client with freeze, run and stop tools has real operational authority. There is no built-in human approval dialog for each action. Limit tools in the client or a policy gateway. The [MCP tool specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) describes the client and user control boundary.
* **Controller** owns canonicalization, lock publication, submission binding, local lifecycle, evidence selection, review, numeric rules and campaign admission. Supported methods refuse replacement of an existing draft, frozen lock or selected evidence by retry. Explicit verification and adjudication append reports. Missing anchors or changed bytes withhold current support.
* **Execution backend** runs the bundle. Treat stage outputs, provider messages, archives and artifact text as untrusted input. A correct digest only binds bytes. A fabricated provider statement may be internally consistent.
* **Verifier operator** provisions local programs and case maps. MCP exposes no installer. Program version and digest select an immutable entry through the provisioning API. A user with unrestricted shell access to the same account can bypass this division.
* **Reviewer** evaluates the exact question, negative controls, comparison scope and remaining uncertainty. A research decision is commentary. It cannot alter controller adjudication.

## Trusted computing base

Protect the controller executable and dependencies, OS and filesystem, process launcher and clock, Python interpreter, operator-provisioned programs and fixtures, retained locks, journals, requests, campaign registrations, attempts and evidence seals. Keep a separate authenticated copy of decisive records when stronger custody is required. Local hashes and an append-oriented journal do not authenticate a hostile host. A principal who can replace a run, seal and journal together is outside the threat model.

The default local workload executes under the launching identity. It can access files, devices, environment variables and the network permitted to that account. The verifier uses a fresh working directory, empty explicit environment, isolated Python flags and JSON over standard input. [Python isolated mode](https://docs.python.org/3/using/cmdline.html#cmdoption-I) narrows import paths. It provides no OS confinement. Do not run untrusted code or install a verifier supplied by the candidate without independent review. Never assume credential-name filtering removes every secret.

In the [zlib example](docs/validation/rattle-zlib.md), replay trusts the packaged recording as an observation. It does not establish who produced the bytes or run Rattle. Supplying `--rattle-bin` authorizes local execution of two specific native programs. The CLI requires the published digests and the stage checks the frozen copies again. Trust in the Rattle specification, build tools and proof checks remains separate from the empirical size claim.

### What can fail closed

| Situation | Supported control behavior | Residual risk |
|---|---|---|
| Draft or source changes before freeze | MCP compares the reviewed candidate ID. A frozen diff or mismatched bundle blocks dispatch. | A permissive or incomplete contract can still ask the wrong question. |
| Duplicate fetch or changed report | A per-run lock serializes selection. Current reads recheck anchored evidence and selected report hashes. | Legacy reports without independent hashes remain historical. Exporting files alone cannot recreate missing authority. |
| Invalid witness, checker failure, missing terminal value or disagreement | Record reasons, quarantine and keep the claim inconclusive. No majority vote or revision of thresholds. | Distinct digests do not guarantee distinct authors or assumptions. |
| Confirmation overlap | Reject shared case IDs or canonical case content across partitions and exact pinned files in declared runner sources and local inputs. | Re-encoding, partial overlap, public seeds, undeclared files, memory, side channels and prior exposure remain possible. |
| Stop or timeout | Local worker records the termination, stops the owned process group and prevents partial evidence promotion. | A dead worker cannot enforce a deadline. Detached descendants, host suspension, scheduling delays and I/O stalls are outside a hard real-time guarantee. |
| Ambiguous campaign submission | Consume the reservation and block resubmission when the outcome is unknown. | An operator must reconcile the original attempt. A standalone run cannot satisfy an arm. The campaign run budget is not host-wide. |
| Archive object drift | Verify manifest identity and object bytes and refuse a conflicting export. | The manifest ID needs a trusted external anchor. The export may contain sensitive data. |

## Deployment rules

Use a dedicated research workspace, an unprivileged identity and reviewed workloads. Never embed credentials in contracts, input bindings, bundles, output, checks or prompts. Keep provider credentials with their official clients. Prefer stdio. Loopback HTTP checks host and origin but has no per-user authorization or public-service protections. Do not expose it through a public listener or proxy. Review what the MCP client sends to its model, including artifacts, commands, absolute paths and research history.

Keep hidden confirmation material under a separate custodian if secrecy matters. For adversarial workloads use an independently administered sandbox, credential and network separation, read-only mounts, scheduler limits and authenticated execution attestations. The candidate does not implement those services.

For an incident, stop new admissions, preserve the original records and hashes, isolate affected outputs, verify an independent copy against an external anchor and record the failure. An explicit successor is required for a changed specification. See the [operator checklist](docs/trust-model/README.md), [rollback plan](MIGRATION_GUIDE.md) and [private reporting policy](SECURITY.md).
