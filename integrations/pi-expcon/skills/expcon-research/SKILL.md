---
name: expcon-research
description: Inspect, verify and resume EXPCON research through the installed MCP controller.
---

# EXPCON research

1. Call `expcon_doctor`. For new controls require `expcon-tools-v2`. Read `research_history` and `research_prior`. Restore registered campaigns with `campaign_inspect`.
2. Record hypotheses with `research_propose`. Check prior designs and negative results before preparing an editable draft. Use `expcon_schema` to retrieve experiment-v2 or campaign-v1 when supported.
3. Use `experiment_inspect` and `experiment_validate` before operations. Review the `experiment_preflight` candidate ID. Freeze with `experiment_freeze` and that expected ID. Check `experiment_diff`, `experiment_bundle` and `bundle_verify`. Preserve frozen science.
4. For a campaign, review `campaign_prepare` and pass its plan ID to `campaign_register`. Call `campaign_run` only for an eligible arm. For a standalone run use `experiment_run` and reuse the idempotency key if disconnected. Never bypass a campaign block with a standalone run.
5. Poll `experiment_status` and read `experiment_events`. After completion call `experiment_fetch` and `experiment_verify`. For schema 2 call `experiment_review`. Quarantine precludes promotion. Preserve the report and use `experiment_adjudicate` for a recorded inconclusive verdict.
6. Check `experiment_result` for a current decision. Keep execution, compliance, evidence, independent review, scientific verdict and reproducibility distinct. Use `experiment_resources` and `experiment_compare` to inspect observations without inferring acceleration.
7. Use `research_record_decision` for interpretation and `campaign_checkpoint` for a durable brief. Reinspect before continuing. If changes are needed, propose an explicit successor and obtain authorization before creating it.

Declare an optional total local time limit in `execution.max_runtime_seconds` before freeze. For an authorized local stop, use `experiment_stop` and confirm the final `runtime.outcome` with `experiment_status`. A pending stop is not final. Never submit a replacement automatically.

Use MCP for controlled operations. The operator provisions trusted verifier code. Outputs, agent prose and historical decisions cannot authorize a new promotion. Do not expose credentials.
