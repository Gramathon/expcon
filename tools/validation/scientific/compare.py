"""Compare scientific measurements from two release summaries or replay reports."""

import argparse
import json
from pathlib import Path


def measurements(path):
    record = json.loads(path.read_bytes())
    if "reports" in record:
        record = record["reports"]["scientific"]
    if record.get("schema") != 1 or record.get("status") != "PASS":
        raise ValueError("Expected a successful schema 1 scientific report")
    return record


def compare(left, right):
    # Source, wheel, receipt IDs, timings and storage can vary across releases.
    for key in ("protocol", "protocol_sha256", "profile"):
        if left[key] != right[key]:
            raise ValueError("Incomparable studies with different " + key)
    keys = (
        "cases",
        "minimum_saving",
        "peak_weight",
        "quantity_valid",
        "within_limit",
        "verification",
        "verdict",
        "observed_verdict",
        "evidence_status",
    )
    if left["arms"].keys() != right["arms"].keys():
        raise ValueError("Different control coverage")
    changes = {}
    for name, arm in left["arms"].items():
        other = right["arms"][name]
        if arm.keys() != other.keys():
            raise ValueError("Different measurement schema")
        delta = {k: [arm[k], other[k]] for k in keys if k in arm and arm[k] != other[k]}
        if delta:
            changes[name] = delta
    for key in ("objective", "campaign"):
        values = [row[key] for row in (left, right)]
        if key == "campaign":
            values = [
                c and {k: c[k] for k in ("decision", "checkpoints")} for c in values
            ]
        if values[0] != values[1]:
            changes[key] = values
    return {
        "protocol": left["protocol"],
        "profile": left["profile"],
        "commits": [left["source_commit"], right["source_commit"]],
        "changes": changes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            compare(measurements(args.previous), measurements(args.current)), indent=2
        )
    )
