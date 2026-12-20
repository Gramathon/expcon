"""Public environment v1. A small weighted DAG with a deliberately missing shortcut."""

import random


def world(seed):
    rng = random.Random(seed)
    edges = [[0, 1, rng.randint(1, 4)]]
    edges.extend([i, i + 1, rng.randint(1, 7)] for i in range(1, 5))
    edges.append([0, 5, rng.randint(6, 22)])
    for i in range(4):
        for j in range(i + 2, 6):
            if (i, j) not in {(0, 5), (1, 5)} and rng.random() < 0.45:
                edges.append([i, j, rng.randint(2, 10)])
    return {"nodes": 6, "edges": sorted(edges)}


def proposals(graph):
    """Fixed policy. Forward relaxation with lexicographic tie breaking."""
    best = [(0, [0])]
    for end in range(1, graph["nodes"]):
        best.append(
            min(
                (best[start][0] + price, best[start][1] + [end])
                for start, stop, price in graph["edges"]
                if stop == end
            )
        )
    return [[0, 1, 5], [0, 1, 5], [0, 5], list(range(6)), best[-1][1]]
