"""Disagreement control only. This reviewer charges the empty pallet twice."""

import json
import sys

request = json.load(sys.stdin)
order = request["fixtures"]["development"]["cases"]["domestic"]
boxes = [order["boxes"][sku] for sku in request["artifacts"]["packing.json"]["boxes"]]
standard = order["units"] * order["boxes"]["standard"]["price"]
observations = {
    "minimum_saving": standard - sum(box["price"] for box in boxes),
    "peak_weight": 1 + sum(box["weight"] for box in boxes),
}
print(
    json.dumps(
        {
            "protocol": "expcon-review-v1",
            "decision": "ACCEPT",
            "observations": observations,
        }
    )
)
