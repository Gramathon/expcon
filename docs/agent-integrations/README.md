# Agent control surface

Configure one absolute executable and an explicit, existing research workspace. Start from a [separate controller environment](../INSTALLATION.md) installed with the MCP extra. The server handles a trusted local workspace. Read [the trust model](../../TRUST_MODEL.md) before granting tools.

## Connect a client

Use the client's equivalent of this stdio configuration. Replace both absolute paths.

```json
{
  "mcpServers": {
    "expcon": {
      "command": "/absolute/controller/bin/expcon-mcp",
      "args": ["--stdio", "--workspace", "/absolute/research"]
    }
  }
}
```

For [Codex CLI](https://developers.openai.com/codex/mcp/) or [Claude Code](https://code.claude.com/docs/en/mcp) use the matching command in a configuration you intend to change. Adding the server persists that configuration. Avoid an existing name collision.

```bash
codex mcp add expcon -- /absolute/controller/bin/expcon-mcp --stdio --workspace /absolute/research
codex mcp get expcon --json
```

```bash
claude mcp add --transport stdio expcon -- /absolute/controller/bin/expcon-mcp --stdio --workspace /absolute/research
claude mcp get expcon
```

With fresh temporary client configurations, Codex CLI 0.179.0 stored the reviewed command. Its [app server](https://developers.openai.com/codex/app-server/) returned all 34 tools with the expected input and output schemas. Claude Code 2.1.263 reported a connected server. The [initial probe](../validation/client-discovery.json) established these two outcomes. The [follow-up](../validation/client-recovery.json) also checked both demo decisions in an ephemeral Codex thread. The CLI produced the two runs first. Through MCP the client identified the controller, inspected each frozen contract, validated it, found a prior attempt with the same design and read the current decision. Run, contract and bundle identities matched. There were zero model turns. Claude Code was checked for connectivity only.

The [optional probe](../../tools/validation/client_discovery.py) creates separate temporary settings and runs the local demo with the installed CLI. Use a reviewed MCP-enabled virtual environment, on a host with both client programs on PATH. The probe uses the Codex app server's experimental `mcpServerStatus/list` and `mcpServer/tool/call` interfaces and Claude Code's English connection message. Inspect local Codex method schemas with `codex app-server generate-json-schema --experimental --out NEW_DIRECTORY`. Other versions can change these interfaces. A read-only thread does not sandbox a separately configured MCP server.

```bash
scratch=$(mktemp -d)
python3 -I tools/validation/client_discovery.py "$scratch/clients" /absolute/controller/bin/expcon-mcp
```

Inspect the reported workspace and controller version with `expcon_doctor`. A client may prefix tool names. In discovery, require the expected `protocol.tool_schema`, experiment and campaign versions and local runtime capability. `expcon-tools-v2` is the EXPCON catalog version, independent of the negotiated MCP transport version. In the tested installation the MCP handshake's `serverInfo.version` was the SDK version 1.30.0. The controller reported 0.3.0rc1 through its own diagnostic tool.

For Pi use the [packaged extension](../../integrations/pi-expcon/README.md). It supplies a research skill and points the host at the Python controller. A configured server of the same name takes precedence. Check `/mcp` and `/expcon-status`. Test SoL-Pi separately. A local Streamable HTTP service is also available with `expcon-mcp --workspace /absolute/research` at `http://127.0.0.1:7680/mcp`. No public or multi-user deployment is supported.

## Use the tools

| Operation | Server tools | Authority |
|---|---|---|
| Discover | `expcon_doctor`, `expcon_schema`, `experiment_list` | Schemas are experiment-v1, experiment-v2 and campaign-v1. Inspect proposed policy locally. |
| Recover and propose | `research_history`, `research_prior`, `research_propose`, `research_record_decision` | Proposals and interpretations are notes. Retrieve actual verdicts before relying on them. |
| Prepare | `experiment_init`, `experiment_inspect`, `experiment_validate`, `experiment_preflight` | Use a new path. Preflight computes a candidate and can report observed input digests. |
| Freeze | `experiment_freeze`, `experiment_diff`, `experiment_bundle`, `bundle_verify` | Pass the reviewed candidate ID, check drift and verify against the expected ID. `experiment_submit` is retained as a deprecated import and freeze operation only. |
| Dispatch | `experiment_run`, `experiment_status`, `experiment_events`, `experiment_stop` | Use an idempotency key per intended attempt. Poll status after a local stop request. |
| Evidence | `experiment_fetch`, `experiment_verify`, `experiment_artifacts`, `artifact_read` | Verify the selected evidence before interpretation. Treat every artifact as untrusted input. |
| Decide | `experiment_review`, `experiment_adjudicate`, `experiment_result`, `experiment_resources`, `experiment_compare` | Require current selected reports. Read execution, compliance, evidence, review, support and reproducibility separately. |
| Continue | `campaign_prepare`, `campaign_register`, `campaign_inspect`, `campaign_run`, `campaign_checkpoint` | Bind the reviewed plan ID and only dispatch an eligible arm. A campaign run has its own reservation. |

Read and validate the experiment before acting. Revalidate before each operation. Call `experiment_run` only on an allowed reviewed bundle. A request might be recorded even if the connection drops. Send the identical payload with the original key to recover the run ID. A lost client does not cancel the job. Wait for RESULTS_AVAILABLE before fetch. Review and adjudication are separate actions. Recovery from a lost chat starts at `research_prior` and `campaign_inspect`.

New admission errors include a machine code and a hint. For example, `CAMPAIGN_CANDIDATE_CHANGED` requires reviewing a fresh preparation. `DUPLICATE_DESIGN` means inspect the previous outcome and justify any deliberate replication. `STOP_REQUESTED` means wait for `runtime.outcome`. Handle SDK errors, legacy status/reason responses and missing or stale reports conservatively. Retrieve the actual schema with MCP tools/list. [The full v2 catalog](expcon-tools-v2.json) snapshots both directions. Output schemas allow additional properties, so tests also inspect the actual status fields. [Compatibility tests](../../tests/research/test_interfaces.py) and [the prior input schemas](../../tests/mcp/fixtures/inputs-v0.2.0.json) cover the original 23 inputs. The candidate exposes 34 tools.

## Install the operating skill

Use a chosen **existing** skills directory. These commands create a new disposable target so they cannot replace a working skill.

```bash
skills=$(mktemp -d)
expcon skill install --target "$skills" --json
expcon skill status --target "$skills" --json
```

Inspect [the skill](../../src/expcon/resources/skills/experiment-contract/SKILL.md) and its references before choosing a real target. A different installed skill requires an explicit reviewed `--replace`. Pi's extension has its own skill. Instructions guide an agent and confer no authority. Keep the checker installer, archive export, credential provisioning and host administration outside MCP. Grant read-only inspection first where possible. Freeze, execution, termination and record-writing tools have real effects. The server does not supply per-user authorization.
