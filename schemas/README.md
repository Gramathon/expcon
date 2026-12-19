# Which schema should a client use?

The unversioned JSON files here are historical reference material. They predate the current packaged schemas. Existing paths are kept for readers of older records. Do not treat them as a validation authority for new experiments.

The controller resolves the [packaged resources](../src/expcon/resources/schemas) through [the contract loader](../src/expcon/contract/contract.py). Choose the exact declared input version.

| Input | Versioned resource |
|---|---|
| Producer-reported observations | [experiment-v1](../src/expcon/resources/schemas/experiment-v1.json) |
| Independent observation review | [experiment-v2](../src/expcon/resources/schemas/experiment-v2.json) |
| Conditional campaign plan | [campaign-v1](../src/expcon/resources/schemas/campaign-v1.json) |

MCP exposes these three definitions through `expcon_schema`. CLI callers should inspect and validate through the installed controller. Additional checks cover dependency order, identity, path safety, acceptance semantics, runtime limits, verifier provisioning and fixture relationships. Passing JSON Schema alone does not authorize execution or establish the validity of an evidence seal. Run, artifact, frozen-contract and evidence object schemas describe minimum fields. The lifecycle and evidence readers enforce the actual bindings.
