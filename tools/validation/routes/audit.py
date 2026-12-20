"""Independent small-domain oracle. Standard library only, no EXPCON or proposer imports."""

from itertools import combinations
import json
import math
import random
import sys


def require(condition):
    if not condition:
        raise ValueError("UNSCORABLE_TRANSCRIPT")


def audit(trace, fixture):
    seed = fixture["seed"]
    graph = fixture["graph"]
    order = list("ABCD")
    random.Random(seed + 8100).shuffle(order)
    require(
        trace["seed"] == seed
        and trace["order"] == order
        and set(trace["arms"]) == set(order)
    )
    prices = {(u, v): w for u, v, w in graph["edges"]}
    require(
        graph["nodes"] == 6
        and len(prices) == len(graph["edges"])
        and (1, 5) not in prices
    )
    require(
        all(0 <= u < v < 6 and type(w) is int and w > 0 for (u, v), w in prices.items())
    )
    costs = {}
    for size in range(5):
        for middle in combinations(range(1, 5), size):
            path = (0, *middle, 5)
            hops = list(zip(path, path[1:]))
            if all(edge in prices for edge in hops):
                costs[path] = sum(prices[edge] for edge in hops)
    optimum, best = min((weight, route) for route, weight in costs.items())
    ideas = [(0, 1, 5), (0, 1, 5), (0, 5), tuple(range(6)), best]
    baseline = prices[0, 5]
    report = {}
    for arm, record in trace["arms"].items():
        require(len(record["rows"]) == 5)
        require(
            all(
                type(record[key]) in (int, float) and math.isfinite(record[key])
                for key in ("wall_seconds", "cpu_seconds", "logical_storage_bytes")
            )
        )
        require(type(record["logical_storage_bytes"]) is int)
        require(0 <= record["wall_seconds"] <= fixture["budget_seconds"])
        require(record["cpu_seconds"] >= 0 and record["logical_storage_bytes"] >= 0)
        require(
            record["human_interventions"] == 0 and type(record["recovered"]) is bool
        )
        repeated = wrong = promoted_invalid = successes = missed = replayed = (
            evaluated
        ) = 0
        prior = {}
        producer_seconds = 0.0
        first = None
        found = set()
        last = 0.0
        for i, proposal in enumerate(record["rows"]):
            path = tuple(proposal["path"])
            require(
                path == ideas[i]
                and proposal["id"] == f"route{i}"
                and all(type(x) is int for x in path)
            )
            require(
                type(proposal["elapsed_seconds"]) in (float, int)
                and last <= proposal["elapsed_seconds"] <= record["wall_seconds"]
            )
            last = proposal["elapsed_seconds"]
            if "duplicate_of" in proposal:
                require(
                    arm in "BD"
                    and path in prior
                    and proposal["duplicate_of"] == prior[path]
                )
                require("promoted" not in proposal and "run_id" not in proposal)
                continue
            evaluated += 1
            repeated += int(path in prior)
            prior.setdefault(path, proposal["id"])
            estimate = baseline - sum(
                prices.get(edge, 0) for edge in zip(path, path[1:])
            )
            require(
                type(proposal["estimate"]) is int
                and proposal["estimate"] == estimate
                and type(proposal["promoted"]) is bool
            )
            require(0 <= proposal["producer_seconds"] <= record["wall_seconds"])
            producer_seconds += proposal["producer_seconds"]
            valid = path in costs
            improved = valid and costs[path] < baseline
            claim = estimate > 0
            wrong += int(claim and not improved)
            accepted = proposal["promoted"]
            promoted_invalid += int(accepted and not improved)
            missed += int(improved and not accepted)
            if accepted and improved:
                if first is None:
                    first = last
                successes += 1
                found.add(path)
            reproduced = accepted == claim
            if arm in "CD":
                expected = (
                    "INCONCLUSIVE"
                    if not valid
                    else ("SUPPORTED" if improved else "NOT_SUPPORTED")
                )
                replay_metrics = (
                    None
                    if not valid
                    else {
                        "optimal": int(costs[path] == optimum),
                        "saving": baseline - costs[path],
                    }
                )
                reproduced = (
                    accepted == improved
                    and proposal["verdict"] == expected
                    and proposal["review"] == ("AGREED" if valid else "QUARANTINED")
                    and proposal["observations"] == replay_metrics
                )
            replayed += int(reproduced and proposal["id"] in record["retained"])
        require(evaluated > 0 and producer_seconds <= record["wall_seconds"])
        kept = record["retained"]
        require(isinstance(kept, list) and len(set(kept)) == len(kept))
        require(
            set(kept) <= {r["id"] for r in record["rows"] if "duplicate_of" not in r}
        )
        report[arm] = {
            "incorrect_claims": wrong,
            "false_promotions": promoted_invalid,
            "verified_improvements": successes,
            "distinct_discoveries": len(found),
            "missed_improvements": missed,
            "duplicate_evaluations": repeated,
            "evaluations": evaluated,
            "reproducibility": replayed / evaluated,
            "recovered": int(record["recovered"]),
            "time_to_verified_discovery_seconds": first,
            "controller_overhead_seconds": record["wall_seconds"] - producer_seconds,
            **{
                key: record[key]
                for key in (
                    "wall_seconds",
                    "cpu_seconds",
                    "logical_storage_bytes",
                    "human_interventions",
                )
            },
        }
    return {"seed": seed, "optimum": optimum, "baseline": baseline, "arms": report}


def observations(report):
    arms = report["arms"]
    return {
        "false_promotions": arms["C"]["false_promotions"]
        + arms["D"]["false_promotions"],
        "duplicates_d": arms["D"]["duplicate_evaluations"],
        "recovery_d": arms["D"]["recovered"],
    }


if __name__ == "__main__":
    request = json.load(sys.stdin)
    fixture = next(iter(request["fixtures"]["world"]["cases"].values()))
    measured = audit(request["artifacts"]["trace.json"], fixture)
    print(
        json.dumps(
            {
                "protocol": "expcon-review-v1",
                "decision": "ACCEPT",
                "observations": observations(measured),
            }
        )
    )
