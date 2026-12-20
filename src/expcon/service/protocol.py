"""Versioned discovery and actionable failure codes shared by CLI and MCP."""

from __future__ import annotations

from typing import Any, Callable

import click

from expcon.contract.contract import ContractError
from expcon.contract.operations import ContractOperationError

TOOLS = "expcon-tools-v2"
CAPABILITIES = {
    "tool_schema": TOOLS,
    "experiment_schemas": [1, 2],
    "review_protocols": ["expcon-review-v1"],
    "campaign_schemas": [1],
    "campaign_backends": ["local"],
    "local_runtime": {
        "limit_field": "execution.max_runtime_seconds",
        "manual_stop": True,
        "default_stage_seconds": 300,
    },
    "checker_installation": "operator-only",
    "execution_boundary": "trusted-host",
}

HINTS = {
    "DUPLICATE_DESIGN": "Retrieve prior outcomes. Declare replicate_of for a deliberate replication.",
    "ARM_NOT_ELIGIBLE": "Inspect the campaign and complete its pending prerequisites.",
    "CAMPAIGN_CANDIDATE_CHANGED": "Prepare the plan again and inspect all identities before registering.",
    "CURRENT_ADJUDICATION_REQUIRED": "Verify the selected evidence, then adjudicate before export.",
    "VERIFIED_EVIDENCE_REQUIRED": "Fetch completed evidence and verify it before continuing.",
    "PARTITION_OVERLAP": "Review the registered case maps before freezing.",
    "INVALID_EVIDENCE": "Preserve the run and inspect the verification errors.",
    "FROZEN_EXPERIMENT_REQUIRED": "Inspect and validate the draft, then freeze the reviewed candidate.",
    "VERIFIED_BUNDLE_REQUIRED": "Verify the frozen bundle against its expected identity before dispatch.",
    "FROZEN_EXPERIMENT_DIVERGED": "Inspect the diff. Preserve frozen science and propose an explicit successor.",
    "BACKEND_NOT_ALLOWED": "Choose an execution backend listed in the frozen contract.",
    "STOP_REQUIRES_LOCAL": "Inspect provider status. No remote cancellation was attempted.",
    "RUN_NOT_ACTIVE": "Read the final outcome with status. A completed run cannot be stopped.",
    "RUN_NOT_FOUND": "Check the run ID and the current workspace.",
    "RUNTIME_LIMIT_REQUIRES_LOCAL": "Use an allowed local backend for a frozen runtime limit.",
    "CONFIRMATION_EXPOSED_TO_RUNNER": "Remove confirmation material from draft execution inputs before freezing.",
}


def response(action: Callable[..., dict], *args: Any, **kwargs: Any) -> dict:
    try:
        return action(*args, **kwargs)
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        RuntimeError,
        ContractError,
        ContractOperationError,
        click.ClickException,
    ) as exc:
        message = str(exc).split(":", 1)[0]
        if isinstance(exc, FileNotFoundError):
            message = "RECORD_NOT_FOUND"
        code = (
            message
            if message.isupper() and message.replace("_", "").isalnum()
            else "CONTROL_REJECTED"
        )
        return {
            "status": "BLOCKED",
            "code": code,
            "hint": HINTS.get(
                code,
                "Inspect the frozen inputs, workspace and recent run events before retrying.",
            ),
            "tool_schema": TOOLS,
        }
