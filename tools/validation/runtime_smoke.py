"""Exercise clean installed CLI and service runtime controls in a new workspace."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from expcon.demo import GRAPH, prepare, freeze, route_contract
from expcon.service.controller import ExperimentService


def main(root):
    policy = prepare(root, GRAPH)
    source = root / "producer.py"
    source.write_text(source.read_text() + "\nimport time\ntime.sleep(30)\n")
    service = ExperimentService(root)
    controller = Path(sys.executable).parent / "expcon"
    outcomes = {}
    for name, seconds in [("timeout", 1), ("manual", 15)]:
        contract = route_contract(root, GRAPH, [0, 2, 3, 4, 5], policy, name)
        contract["execution"]["max_runtime_seconds"] = seconds
        ref = freeze(service, contract)
        service.inspect(ref)
        service.validate(ref)

        def command(*args):
            service.validate(ref)
            result = subprocess.run(
                [controller, *args, "--json"],
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
                timeout=20,
            )
            return json.loads(result.stdout)

        request = command("run", ref, "--detach", "--idempotency-key", name)
        run_id = request["run_id"]
        stop = None
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            service.validate(ref)
            status = service.status(run_id)
            if status.get("state") == "FAILED_EXECUTION":
                break
            if status.get("status") in {"ERROR", "BLOCKED"}:
                raise ValueError("Worker startup failure")
            runtime = status.get("runtime") or {}
            if name == "manual" and runtime.get("outcome") == "RUNNING" and not stop:
                stop = command("stop", run_id)
                if stop["status"] != "STOP_REQUESTED":
                    raise ValueError("Stop request failed")
            time.sleep(0.1)
        else:
            raise ValueError("Runtime control did not finish")
        result = command("status", run_id)
        if result["runtime"]["max_runtime_seconds"] != seconds:
            raise ValueError("Limit mismatch")
        service.validate(ref)
        decision = service.adjudicate(run_id)
        if (
            decision["scientific_verdict"] != "INCONCLUSIVE"
            or decision["evidence_valid"]
        ):
            raise ValueError("Partial work admitted")
        outcomes[name] = result["runtime"]["outcome"]
    if outcomes != {"manual": "CANCELLED", "timeout": "TIMED_OUT"}:
        raise ValueError("Unexpected termination")
    print(json.dumps(outcomes, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
