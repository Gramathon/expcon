"""Find a cheap exact order. The runner only receives the development tariff."""

import json
import sys
from pathlib import Path


def cheapest(order, *, shortage=0, ignore_weight=False):
    """Dynamic program on delivered units and weight, with a deterministic tie break."""
    target = order["units"] - shortage
    boxes = order["boxes"]
    frontier = [{} for _ in range(target + 1)]
    frontier[0][0] = (0, ())
    for units, states in enumerate(frontier):
        for weight, (cost, choices) in states.items():
            for name, box in boxes.items():
                count = units + box["size"]
                load = weight + box["weight"]
                if count > target or (load > order["max_weight"] and not ignore_weight):
                    continue
                candidate = (cost + box["price"], (*choices, name))
                previous = frontier[count].get(load)
                if previous is None or candidate < previous:
                    frontier[count][load] = candidate
    return min(frontier[target].values())[1]


def propose(order, method):
    if method == "baseline":
        chosen = ["standard"] * order["units"]
    elif method == "negative":
        chosen = ["express"] * order["units"]
    elif method in ("optimise", "underfill", "overweight"):
        chosen = cheapest(
            order,
            shortage=int(method == "underfill"),
            ignore_weight=method == "overweight",
        )
    else:
        raise ValueError("Unregistered algorithm")
    cost = sum(order["boxes"][name]["price"] for name in chosen)
    benchmark = order["units"] * order["boxes"]["standard"]["price"]
    return {"boxes": list(chosen)}, {"quoted_saving": benchmark - cost}


if __name__ == "__main__":
    bundle = Path(sys.argv[sys.argv.index("--bundle-root") + 1])
    output = Path(sys.argv[sys.argv.index("--output-root") + 1])
    spec = json.loads((bundle / "resolved_contract.json").read_bytes())[
        "scientific_parameters"
    ]
    witness, proxy = propose(spec["order"], spec["method"])
    for name, record in [("packing", witness), ("metrics", proxy)]:
        (output / f"{name}.json").write_text(json.dumps(record, sort_keys=True) + "\n")
