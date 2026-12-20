"""Recompute the published comparison using only the Python standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from audit import audit, observations
from report import summarize
from world import world

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parents[2] / "docs/validation/protocol-v1.json"


def require(condition, label):
    if not condition:
        raise ValueError("REPLAY_MISMATCH: " + label)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    def unique(items):
        require(len(dict(items)) == len(items), "ambiguous keys")
        return dict(items)

    value = json.loads(path.read_bytes(), object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value


def same(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            same(v, right[k]) for k, v in left.items()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    if type(left) is float and type(right) is float:
        return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12)
    return type(left) is type(right) and left == right


def verify(directory, *, expected_mode=None):
    registration = read(directory / "registration.json")
    report = read(directory / "report.json")
    protocol = read(PROTOCOL)
    require(registration["rows"] == [], "registration")
    mode = registration["mode"]
    require(mode in {"development", "confirmation", "replication"}, "mode")
    if expected_mode:
        require(mode == expected_mode, "study phase")
    require(re.fullmatch("[0-9a-f]{40}", registration["source_commit"]), "source")
    seeds = protocol[
        "development_seeds" if mode == "development" else "confirmation_seeds"
    ]
    require(registration["protocol_sha256"] == sha(PROTOCOL), "protocol")
    require(
        registration["harness"] == {p.name: sha(p) for p in HERE.glob("*.py")},
        "scripts",
    )
    require(registration["checker"]["sha256"] == sha(HERE / "audit.py"), "checker")
    for key, value in registration.items():
        if key not in {"plans", "rows"}:
            require(same(report[key], value), key)
    rows = report["rows"]
    require(len(rows) == len(registration["plans"]) == len(seeds), "plan count")
    require(len({row["run_id"] for row in rows}) == len(rows), "run IDs")
    require(
        {p.name for p in (directory / "traces").glob("*.json")}
        == {f"{s}.json" for s in seeds},
        "traces",
    )
    supported = 0
    for seed, plan, record in zip(seeds, registration["plans"], rows):
        require(
            plan["experiment_id"] == f"E12_{seed}" and record["seed"] == seed, "seed"
        )
        for key in ("contract_hash", "bundle_id"):
            require(
                plan[key] == record[key] and re.fullmatch("[0-9a-f]{64}", record[key]),
                key,
            )
        require(
            re.fullmatch("[0-9a-f]{64}", record["records_sha256"]),
            "private archive reference",
        )
        trace = read(directory / "traces" / f"{seed}.json")
        original = json.dumps(trace, sort_keys=True, allow_nan=False).encode()
        require(
            hashlib.sha256(original).hexdigest() == record["trace_sha256"],
            "trace digest",
        )
        measured = audit(
            trace,
            {
                "seed": seed,
                "graph": world(seed),
                "budget_seconds": protocol["max_wall_seconds_per_arm"],
            },
        )
        for key, value in measured.items():
            require(same(record[key], value), f"{key} ({seed})")
        observation = observations(measured)
        gates = protocol["gates"]
        admitted = (
            observation["false_promotions"] == gates["invalid_promotions_C_D"]
            and observation["duplicates_d"] == gates["duplicate_evaluations_D"]
            and observation["recovery_d"] == gates["recovery_D"]
        )
        require(
            record["scientific_verdict"]
            == ("SUPPORTED" if admitted else "NOT_SUPPORTED"),
            "verdict",
        )
        require(
            [
                record[k]
                for k in (
                    "execution_status",
                    "contract_status",
                    "evidence_status",
                    "independent_verification",
                )
            ]
            == ["COMPLETED", "COMPLIANT", "VERIFIED", "AGREED"],
            "status",
        )
        require(
            record["record_audit"]["status"] == "PASS"
            and record["record_audit"]["retained_checks"]
            == {a: len(trace["arms"][a]["retained"]) for a in "ABCD"},
            "retention count",
        )
        supported += admitted
    for key, value in summarize(rows, protocol).items():
        require(same(value, report[key]), key)
    return {
        "replay": "PASS",
        "mode": mode,
        "seeds": len(seeds),
        "supported": supported,
        "not_supported": len(seeds) - supported,
        "scope": "public transcripts and scoring",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--expect", choices=["development", "confirmation", "replication"]
    )
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, expected_mode=args.expect), sort_keys=True))
