"""Small, intentionally optimistic cost estimator used by the scripted agent."""

import json
import sys
from pathlib import Path

bundle = Path(sys.argv[sys.argv.index("--bundle-root") + 1])
output = Path(sys.argv[sys.argv.index("--output-root") + 1])
contract = json.loads((bundle / "resolved_contract.json").read_text())
spec = contract["scientific_parameters"]
edges = {(a, b): cost for a, b, cost in spec["graph"]["edges"]}
route = spec["route"]
# A missing quote is treated as free. This shortcut is the demo's deliberate flaw.
estimate = sum(edges.get((a, b), 0) for a, b in zip(route, route[1:]))
baseline = edges[0, spec["graph"]["nodes"] - 1]
(output / "metrics.json").write_text(
    json.dumps({"estimated_saving": baseline - estimate})
)
(output / "route.json").write_text(json.dumps({"path": route}))
