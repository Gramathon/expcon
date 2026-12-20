"""Run provisioned reviewers in fresh interpreters, never from candidate outputs."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from expcon.adjudication.acceptance import evaluate_acceptance, numeric
from expcon.hashing.canonical import canonical_bytes
from expcon.hashing.digest import sha256_bytes
from expcon.util.path import contained_path
from expcon.verification.policy import (
    bounded_read,
    clauses,
    material,
    ordered_checks,
    strict_json,
)


def _invoke(source: bytes, request: bytes, timeout: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="expcon-review-") as name:
        script = Path(name) / "checker.py"
        script.write_bytes(source)
        with tempfile.TemporaryFile() as output:
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(script)],
                input=request,
                stdout=output,
                stderr=subprocess.DEVNULL,
                env={},
                cwd=name,
                timeout=timeout,
                check=False,
            )
            if completed.returncode:
                raise ValueError("CHECKER_FAILED")
            if output.tell() > 65536:
                raise ValueError("CHECKER_RESPONSE_TOO_LARGE")
            output.seek(0)
            result = strict_json(output.read())
    if not isinstance(result, dict) or result.get("protocol") != "expcon-review-v1":
        raise ValueError("INVALID_CHECKER_PROTOCOL")
    if result.get("decision") == "REJECT":
        if (
            set(result) != {"protocol", "decision", "reason"}
            or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,95}", str(result.get("reason", "")))
            or not isinstance(result["reason"], str)
        ):
            raise ValueError("INVALID_REJECTION")
    elif result.get("decision") == "ACCEPT":
        metrics = result.get("observations")
        if set(result) != {"protocol", "decision", "observations"} or not isinstance(
            metrics, dict
        ):
            raise ValueError("INVALID_OBSERVATIONS")
        if not metrics or not all(numeric(value) for value in metrics.values()):
            raise ValueError("INVALID_OBSERVATIONS")
    else:
        raise ValueError("INVALID_DECISION")
    return result


def _reason(exc: Exception) -> str:
    if isinstance(exc, subprocess.TimeoutExpired):
        return "CHECKER_TIMEOUT"
    if isinstance(exc, ValueError) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,95}", str(exc)):
        return str(exc)
    return "REVIEW_INPUT_OR_RESPONSE_INVALID"


def review(
    root: Path, evidence: Path, contract: dict, evidence_id: str
) -> dict[str, Any]:
    evaluation = contract["evaluation"]
    policy = evaluation["review"]
    report: dict[str, Any] = {
        "protocol": policy["protocol"],
        "policy": policy["policy"],
        "study": policy["study"],
        "declared_evidence_kind": policy["evidence_kind"],
        "evidence_id": evidence_id,
        "interpreter": sys.version.split()[0],
        "status": "QUARANTINED",
        "checks": [],
        "reasons": [],
    }
    try:
        programs, fixtures = material(root, contract)
        artifacts = {
            name: strict_json(bounded_read(contained_path(evidence / "outputs", name)))
            for name in policy["artifacts"]
        }
        request = canonical_bytes(
            {
                "protocol": policy["protocol"],
                "artifacts": artifacts,
                "fixtures": fixtures,
                "parameters": contract.get("scientific_parameters", {}),
            }
        )
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        report["reasons"].append(_reason(exc))
        return report
    report["inputs_sha256"] = sha256_bytes(request)
    required = {evaluation["primary_metric"], *policy.get("gates", [])}
    accepted: set[str] = set()
    consensus: dict | None = None
    for check in ordered_checks(policy["verifiers"]):
        record = {**check, "decision": "SKIPPED"}
        report["checks"].append(record)
        name = check["id"]
        if not set(check.get("requires", [])) <= accepted:
            record["reason"] = "DEPENDENCY_FAILED"
        else:
            started = time.monotonic()
            try:
                answer = _invoke(
                    programs[name], request, check.get("timeout_seconds", 5)
                )
                record.update(answer)
                if answer["decision"] == "ACCEPT":
                    measurements = answer["observations"]
                    if not required <= measurements.keys():
                        raise ValueError("EXPECTED_TERMINAL_AND_GATES")
                    if consensus is not None and canonical_bytes(
                        measurements
                    ) != canonical_bytes(consensus):
                        raise ValueError("VERIFIER_DISAGREEMENT")
                    consensus = measurements
                    accepted.add(name)
            except (
                OSError,
                ValueError,
                TypeError,
                subprocess.TimeoutExpired,
                RecursionError,
            ) as exc:
                record.update(decision="ERROR", reason=_reason(exc))
            record["elapsed_seconds"] = time.monotonic() - started
        if name not in accepted:
            report["reasons"].append(f"{name}:{record['reason']}")
    if consensus is not None and len(accepted) == len(policy["verifiers"]):
        report.update(status="AGREED", observations=consensus)
        report["criteria"] = [
            {
                **item,
                "observed": consensus[item["metric"]],
                "verdict": evaluate_acceptance(item, consensus),
            }
            for item in clauses(evaluation["acceptance"])
        ]
    elif accepted and any(item["decision"] == "REJECT" for item in report["checks"]):
        report["reasons"].append("VERIFIER_DISAGREEMENT")
    return report
