"""Admission of review policies, operator-provisioned checkers and case maps."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from expcon.adjudication.acceptance import validate_acceptance
from expcon.hashing.digest import sha256_bytes, sha256_hex
from expcon.util.path import contained_path, safe_identifier

MAX_BYTES = 4 * 1024 * 1024


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("AMBIGUOUS_JSON_KEY")
        result[key] = value
    return result


def strict_json(raw: bytes) -> Any:
    """Reject ambiguous keys and non-finite numbers, including exponent overflow."""
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    json.dumps(value, allow_nan=False)
    return value


def bounded_read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("REVIEW_INPUT_UNAVAILABLE")
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("REVIEW_INPUT_TOO_LARGE")
    return data


def _path(root: Path, kind: str, key: str) -> Path:
    if kind not in {"verifiers", "fixtures"}:
        raise ValueError("UNKNOWN_REVIEW_MATERIAL")
    return contained_path(root.resolve(), f".expcon/trust/{kind}/{key}")


def provision(
    root: Path,
    source: Path,
    *,
    verifier_id: str | None = None,
    version: str | None = None,
) -> dict[str, str]:
    """Explicit operator action. The agent has no installation tool."""
    data = bounded_read(source)
    digest = sha256_bytes(data)
    record = {"sha256": digest}
    if verifier_id is not None and version is not None:
        record.update(id=safe_identifier(verifier_id), version=safe_identifier(version))
        path = _path(root, "verifiers", f"{verifier_id}/{version}.py")
        compile(data, "verifier.py", "exec")
    elif verifier_id is None and version is None:
        _cases(data)
        path = _path(root, "fixtures", f"{digest}.json")
    else:
        raise ValueError("VERIFIER_ID_AND_VERSION_REQUIRED")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            if bounded_read(path) != data:
                raise ValueError("TRUSTED_VERSION_ALREADY_EXISTS") from None
    return record


def clauses(rule: dict) -> list[dict]:
    if "all" in rule:
        return [item for child in rule["all"] for item in clauses(child)]
    return [rule]


def ordered_checks(checks: list[dict]) -> list[dict]:
    pending = list(checks)
    done: dict[str, dict] = {}
    while pending:
        ready = next(
            (c for c in pending if set(c.get("requires", [])) <= done.keys()), None
        )
        if ready is None:
            raise ValueError("UNKNOWN_OR_CYCLIC_VERIFIER_DEPENDENCY")
        done[ready["id"]] = ready
        pending.remove(ready)
    return list(done.values())


def check_exposure(contract: dict, digests: Iterable[str | None]) -> None:
    """Reject an exact confirmation file in a declared runner input or source tree."""
    hidden = {
        f["sha256"]
        for f in contract["evaluation"]["review"].get("fixtures", [])
        if f["partition"] == "confirmation"
    }
    if hidden.intersection(digests):
        raise ValueError("CONFIRMATION_EXPOSED_TO_RUNNER")


def validate_policy(contract: dict) -> None:
    evaluation = contract["evaluation"]
    policy = evaluation["review"]
    rule = evaluation["acceptance"]
    validate_acceptance(rule)
    terminal = evaluation["primary_metric"]
    gates = set(policy.get("gates", []))
    metrics = {leaf["metric"] for leaf in clauses(rule)}
    if terminal in gates or metrics != (gates | {terminal}):
        raise ValueError("TERMINAL_AND_ALL_GATES_REQUIRED")
    if metrics.intersection(policy.get("proxies", [])):
        raise ValueError("PROXY_CANNOT_DECIDE")
    if not set(policy["artifacts"]) <= set(contract["outputs"]["required"]):
        raise ValueError("REVIEW_ARTIFACT_MUST_BE_REQUIRED")
    checks = policy["verifiers"]
    for check in checks:
        safe_identifier(check["id"])
        safe_identifier(check["version"])
    for key in ("id", "sha256"):
        if len({c[key] for c in checks}) != len(checks):
            raise ValueError("DUPLICATE_VERIFIER")
    ordered_checks(checks)
    fixtures = policy.get("fixtures", [])
    if len({f["id"] for f in fixtures}) != len(fixtures):
        raise ValueError("DUPLICATE_FIXTURE_ID")
    hidden = {f["sha256"] for f in fixtures if f["partition"] == "confirmation"}
    if policy["study"] == "prospective" and not hidden:
        raise ValueError("CONFIRMATION_REQUIRED")
    execution = contract["execution"]
    bindings: list[str | None] = []
    for stage in execution["stages"]:
        invocation = stage.get("invocation", execution.get("invocation")) or {}
        bindings.extend(
            spec.get("sha256") for spec in invocation.get("inputs", {}).values()
        )
    for dataset in contract.get("data", {}).get("datasets", []):
        if isinstance(dataset, dict):
            bindings.append(dataset.get("sha256"))
    check_exposure(contract, bindings)


def _cases(raw: bytes) -> dict:
    cases = strict_json(raw)
    if not isinstance(cases, dict) or not cases or not all(cases):
        raise ValueError("EXPECTED_NONEMPTY_NAMED_CASE_MAP")
    return cases


def material(root: Path, contract: dict) -> tuple[dict[str, bytes], dict[str, dict]]:
    """Load exact bytes once so the checked program is the one executed."""
    policy = contract["evaluation"]["review"]
    programs = {}
    for check in policy["verifiers"]:
        key = f"{check['id']}/{check['version']}.py"
        source = bounded_read(_path(root, "verifiers", key))
        if sha256_bytes(source) != check["sha256"]:
            raise ValueError("VERIFIER_DIGEST_MISMATCH")
        programs[check["id"]] = source
    fixtures = {}
    seen: dict[str, set[str]] = {"development": set(), "confirmation": set()}
    for fixture in policy.get("fixtures", []):
        digest = fixture["sha256"]
        raw = bounded_read(_path(root, "fixtures", f"{digest}.json"))
        if sha256_bytes(raw) != digest:
            raise ValueError("FIXTURE_DIGEST_MISMATCH")
        cases = _cases(raw)
        for name, value in cases.items():
            seen[fixture["partition"]].update(
                ("id:" + name, "content:" + sha256_hex(value))
            )
        fixtures[fixture["id"]] = {"partition": fixture["partition"], "cases": cases}
    if seen["development"] & seen["confirmation"]:
        raise ValueError("PARTITION_OVERLAP")
    return programs, fixtures
