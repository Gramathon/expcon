"""Reference B. Validate each hop and compute the optimum by relaxation."""

import json
import math
import sys

message = json.load(sys.stdin)
instance = message["fixtures"]["graph"]["cases"]["sample"]
size = instance["nodes"]
prices = [[math.inf] * size for _ in range(size)]
for u, v, weight in instance["edges"]:
    prices[u][v] = weight
distance = [0] + [math.inf] * (size - 1)
for j in range(1, size):
    distance[j] = min(distance[i] + prices[i][j] for i in range(j))
steps = message["artifacts"]["route.json"]["path"]
cost = math.inf
if (
    isinstance(steps, list)
    and len(steps) >= 2
    and steps == message["parameters"]["route"]
    and steps[0] == 0
    and steps[-1] == size - 1
    and all(type(k) is int and 0 <= k < size for k in steps)
):
    cost = sum(prices[steps[i - 1]][steps[i]] for i in range(1, len(steps)))
answer: dict = {"protocol": "expcon-review-v1"}
if math.isfinite(cost):
    answer.update(
        decision="ACCEPT",
        observations={
            "saving": prices[0][-1] - cost,
            "optimal": int(cost == distance[-1]),
        },
    )
else:
    answer.update(decision="REJECT", reason="MISSING_OR_INVALID_HOP")
print(json.dumps(answer))
