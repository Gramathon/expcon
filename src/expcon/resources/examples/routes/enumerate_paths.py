"""Reference A. Enumerate every source-to-target path in this tiny DAG."""

import json
import sys

request = json.load(sys.stdin)
graph = request["fixtures"]["graph"]["cases"]["sample"]
route = request["artifacts"]["route.json"]["path"]
end = graph["nodes"] - 1
paths: dict[tuple[int, ...], int] = {}


def walk(prefix, weight):
    if prefix[-1] == end:
        paths[prefix] = weight
        return
    for start, stop, cost in graph["edges"]:
        if start == prefix[-1] and stop > start:
            walk(prefix + (stop,), weight + cost)


walk((0,), 0)
result: dict
if (
    not isinstance(route, list)
    or not all(type(n) is int for n in route)
    or route != request["parameters"]["route"]
    or tuple(route) not in paths
):
    result = {"decision": "REJECT", "reason": "NO_SUCH_PATH"}
else:
    actual = paths[tuple(route)]
    result = {
        "decision": "ACCEPT",
        "observations": {
            "saving": paths[0, end] - actual,
            "optimal": int(actual == min(paths.values())),
        },
    }
print(json.dumps({"protocol": "expcon-review-v1", **result}))
