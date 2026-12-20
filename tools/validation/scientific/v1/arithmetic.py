"""Reconstruct the bill with integer dot products over a box histogram."""

import json
import sys
from collections import Counter


def audit(message):
    names = message["artifacts"]["packing.json"]["boxes"]
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        return {"decision": "REJECT", "reason": "INVALID_PACKING"}
    counts = Counter(names)
    savings, weights = [], []
    for fixture in message["fixtures"].values():
        for order in fixture["cases"].values():
            catalog = order["boxes"]
            if counts.keys() - catalog.keys():
                return {"decision": "REJECT", "reason": "UNKNOWN_BOX"}

            def total(field):
                return sum(counts[n] * box[field] for n, box in catalog.items())

            if total("size") != order["units"]:
                return {"decision": "REJECT", "reason": "WRONG_QUANTITY"}
            savings.append(
                order["units"] * catalog["standard"]["price"] - total("price")
            )
            weights.append(total("weight"))
    return {
        "decision": "ACCEPT",
        "observations": {"minimum_saving": min(savings), "peak_weight": max(weights)},
    }


if __name__ == "__main__":
    print(json.dumps({"protocol": "expcon-review-v1", **audit(json.load(sys.stdin))}))
