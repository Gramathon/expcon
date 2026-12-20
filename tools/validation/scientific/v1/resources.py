"""Load boxes one by one. Report actual weight even when the limit is exceeded."""

import json
import sys


def weigh(request):
    load = request["artifacts"]["packing.json"]["boxes"]
    if not isinstance(load, list):
        return {"decision": "REJECT", "reason": "INVALID_LOAD"}
    peak = 0
    margins = []
    for partition in request["fixtures"].values():
        for shipment in partition["cases"].values():
            left = shipment["units"]
            balance = left * shipment["boxes"]["standard"]["price"]
            weight = 0
            for sku in load:
                if not isinstance(sku, str) or sku not in shipment["boxes"]:
                    return {"decision": "REJECT", "reason": "UNKNOWN_BOX"}
                item = shipment["boxes"][sku]
                left -= item["size"]
                balance -= item["price"]
                weight += item["weight"]
                peak = max(peak, weight)
            if left:
                return {"decision": "REJECT", "reason": "INCOMPLETE_OR_EXCESS_LOAD"}
            margins.append(balance)
    return {
        "decision": "ACCEPT",
        "observations": {"minimum_saving": min(margins), "peak_weight": peak},
    }


if __name__ == "__main__":
    print(json.dumps({"protocol": "expcon-review-v1", **weigh(json.load(sys.stdin))}))
