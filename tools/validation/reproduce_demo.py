"""Independently replay the two public route decisions with the standard library."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path


def require(value):
    if not value:
        raise ValueError("Demo reproduction mismatch")


def read(root, name, expected=None):
    path = (root / name).resolve()
    path.relative_to(root.resolve())
    data = path.read_bytes()
    if expected is not None:
        require(hashlib.sha256(data).hexdigest() == expected)
    return json.loads(data)


def verify(workspace):
    # The public specification is fixed independently of the producer's report.
    costs = {
        (0, 1): 2,
        (0, 2): 1,
        (1, 3): 7,
        (2, 3): 2,
        (3, 4): 2,
        (4, 5): 2,
        (0, 5): 15,
    }
    legal = {}
    for count in range(5):
        for interior in combinations(range(1, 5), count):
            route = (0, *interior, 5)
            edges = list(zip(route, route[1:]))
            if all(e in costs for e in edges):
                legal[route] = sum(costs[e] for e in edges)
    optimum = min(legal.values())
    folder = workspace / ".expcon"
    history = read(folder, "research_history.json")
    ideas = history["proposals"]
    decisions = history["decisions"]
    require(len(ideas) == len(decisions) == 2)
    first = decisions[0]["referenced_runs"][0]
    require(ideas[1]["successor_of"] == first)
    results = []
    for idea, decision in zip(ideas, decisions):
        (run_id,) = decision["referenced_runs"]
        require(Path(run_id).name == run_id and run_id.startswith("run-"))
        directory = folder / "runs" / run_id
        snapshot = read(directory, "run.json")
        require(snapshot["run_id"] == run_id and snapshot["state"] == "ADJUDICATED")
        meta = snapshot["metadata"]
        evidence = directory / "evidence_versions" / Path(meta["evidence_path"]).name
        (seal,) = meta["evidence_seals"]
        manifest = read(evidence, "evidence_manifest.json", seal["manifest_sha256"])
        require(
            seal["evidence_id"] == manifest["evidence_id"]
            and manifest["run_id"] == run_id
        )
        hashes = read(evidence, "hashes.json", manifest["hashes_sha256"])["files"]
        contract = read(
            evidence, "resolved_contract.json", hashes["resolved_contract.json"]
        )
        graph = contract["scientific_parameters"]["graph"]
        require(graph["nodes"] == 6 and len(graph["edges"]) == len(costs))
        require({(i, j): c for i, j, c in graph["edges"]} == costs)
        candidate = read(evidence, "outputs/route.json", hashes["outputs/route.json"])[
            "path"
        ]
        require(
            candidate == idea["route"] == contract["scientific_parameters"]["route"]
        )
        require(all(type(n) is int for n in candidate))
        route = tuple(candidate)
        estimated = read(
            evidence, "outputs/metrics.json", hashes["outputs/metrics.json"]
        )["estimated_saving"]
        price = legal.get(route)
        saving = costs[0, 5] - price if price is not None else None
        verdict = (
            "INCONCLUSIVE"
            if price is None
            else ("SUPPORTED" if saving > 0 and price == optimum else "NOT_SUPPORTED")
        )
        actual = read(workspace, meta["adjudication_path"], meta["adjudication_sha256"])
        require(actual["details"]["evidence_id"] == seal["evidence_id"])
        require(actual["scientific_verdict"] == verdict == decision["interpretation"])
        require(
            actual["independent_verification"]
            == ("QUARANTINED" if price is None else "AGREED")
        )
        results.append(
            {
                "path": candidate,
                "estimated": estimated,
                "actual_saving": saving,
                "replayed": verdict,
            }
        )
    require([r["estimated"] for r in results] == [13, 8])
    require([r["actual_saving"] for r in results] == [None, 8])
    return {
        "status": "PASS",
        "scope": "sealed route observations and fixed public graph",
        "optimum_cost": optimum,
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    print(json.dumps(verify(parser.parse_args().workspace.resolve()), indent=2))
