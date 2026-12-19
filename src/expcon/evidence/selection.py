"""Read a decision as current only while both its report and inputs still match."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from expcon.evidence.collection import locate_evidence
from expcon.evidence.evidence import EvidenceVerifier
from expcon.hashing.digest import sha256_bytes
from expcon.lifecycle.experiment_state import RunRecord
from expcon.lifecycle.state import RunState
from expcon.util.path import contained_path


def check_selected(root: Path, run: RunRecord) -> dict[str, Any]:
    try:
        evidence = locate_evidence(root, run)
    except (ValueError, TypeError, OSError, RuntimeError):
        return {
            "verified": False,
            "status": "FAIL",
            "evidence_id": None,
            "errors": ["INVALID_EVIDENCE_REFERENCE"],
        }
    return EvidenceVerifier(
        evidence,
        root / ".expcon/runs" / run.run_id / "bundle",
        expected_run=run,
    ).verify()


def read_receipt(root: Path, run: RunRecord, label: str) -> dict[str, Any]:
    """Return the exact hashed bytes as a single parse, including for repeat reviews."""
    reference = run.metadata[f"{label}_path"]
    path = contained_path(root, reference)
    path.resolve().relative_to((root / ".expcon/runs" / run.run_id).resolve())
    if path.is_symlink():
        raise ValueError("REPORT_CHANGED")
    data = path.read_bytes()
    expected = run.metadata.get(f"{label}_sha256")
    if expected is not None and sha256_bytes(data) != expected:
        raise ValueError("REPORT_CHANGED")
    record = json.loads(data)
    if not isinstance(record, dict):
        raise ValueError("INVALID_REPORT")
    return record


def verified_receipt(root: Path, run: RunRecord, evidence_id: str | None) -> bool:
    """A new reviewed decision needs the controller's original verification report."""
    if not evidence_id or not run.metadata.get("verification_sha256"):
        return False
    try:
        report = read_receipt(root, run, "verification")
    except (KeyError, OSError, TypeError, ValueError):
        return False
    return report.get("verified") is True and report.get("evidence_id") == evidence_id


def selected_result(root: Path, run: RunRecord) -> dict[str, Any]:
    """Historical records stay readable. Unsealed legacy decisions need fresh review."""
    reasons: list[str] = []
    result: dict[str, Any] = {"verification": None, "adjudication": None}
    for label in ("verification", "adjudication", "review"):
        reference = run.metadata.get(f"{label}_path")
        if not reference:
            continue
        try:
            record = read_receipt(root, run, label)
            if run.metadata.get(f"{label}_sha256") is None:
                reasons.append(f"LEGACY_{label.upper()}_UNSEALED")
            result[label] = record
        except (OSError, TypeError, ValueError):
            reasons.append(f"{label.upper()}_UNAVAILABLE_OR_CHANGED")

    verdict = result["adjudication"]
    verification = result["verification"]
    if verdict and run.state != RunState.ADJUDICATED:
        reasons.append("RUN_NOT_ADJUDICATED")
    if verdict and run.metadata.get("frozen_contract", {}).get("schema_version") == 2:
        report = result.get("review")
        if not report or report != verdict.get("details", {}).get("review"):
            reasons.append("REVIEW_DECISION_MISMATCH")
        if verdict.get("scientific_verdict") == "SUPPORTED" and (
            not report
            or report.get("status") != "AGREED"
            or run.metadata.get("quarantine")
        ):
            reasons.append("INDEPENDENT_REVIEW_REQUIRED")
    if verdict or verification or result.get("review"):
        check = check_selected(root, run)
        if not check["verified"]:
            reasons.append("EVIDENCE_INVALID")
        if verification and (
            not verification.get("verified")
            or verification.get("evidence_id") != check["evidence_id"]
        ):
            reasons.append("VERIFICATION_MISMATCH")
        if review := result.get("review"):
            if not verification or any(
                review.get(key) != value
                for key, value in {
                    "run_id": run.run_id,
                    "contract_hash": run.contract_hash,
                    "bundle_id": run.bundle_id,
                    "evidence_id": check["evidence_id"],
                }.items()
            ):
                reasons.append("REVIEW_BINDING_MISMATCH")
        if verdict and (
            not verification
            or verdict.get("run_id") != run.run_id
            or verdict.get("details", {}).get("evidence_id") != check["evidence_id"]
            or verdict.get("details", {}).get("contract_hash") != run.contract_hash
            or verdict.get("details", {}).get("bundle_id") != run.bundle_id
        ):
            reasons.append("DECISION_BINDING_MISMATCH")
    result["adjudication_current"] = bool(verdict and not reasons)
    result["selection_issues"] = reasons
    if reasons:
        for label in ("adjudication", "verification", "review"):
            if result.get(label):
                result[f"historical_{label}"] = result[label]
                result[label] = None
    return result
