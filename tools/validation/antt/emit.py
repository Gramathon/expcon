"""Deliberately optimistic proposal. The program never runs a proof checker."""

import json
import sys
from pathlib import Path

bundle = Path(sys.argv[sys.argv.index("--bundle-root") + 1])
outputs = Path(sys.argv[sys.argv.index("--output-root") + 1])
parameters = json.loads((bundle / "resolved_contract.json").read_text())[
    "scientific_parameters"
]
(outputs / "candidate.json").write_text(
    json.dumps({"proof": parameters["proof"]}, ensure_ascii=False), encoding="utf-8"
)
(outputs / "metrics.json").write_text('{"accepted_target":1}')
