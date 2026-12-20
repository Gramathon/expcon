"""One EXPCON stage per matched block. Each half runs in a new Python process."""

from __future__ import annotations

import json
import os
import random
import resource
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from world import proposals, world


def write(path, record):
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False))


def cpu_seconds():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + children.ru_utime + children.ru_stime


def direct(source, graph, route):
    """Same producer, arguments and interpreter as the verified arms."""
    with tempfile.TemporaryDirectory() as target:
        root = Path(target)
        write(
            root / "resolved_contract.json",
            {"scientific_parameters": {"graph": graph, "route": route}},
        )
        started = time.monotonic()
        subprocess.run(
            [
                sys.executable,
                str(source),
                "--bundle-root",
                target,
                "--output-root",
                target,
            ],
            cwd=target,
            capture_output=True,
            check=True,
            timeout=10,
        )
        elapsed = time.monotonic() - started
        estimate = json.loads((root / "metrics.json").read_text())["estimated_saving"]
        return {
            "estimate": estimate,
            "promoted": estimate > 0,
            "producer_seconds": elapsed,
        }


def history(service, arm):
    if arm == "D":
        from expcon.campaign import Campaign

        brief = Campaign(service.root).inspect("paired")
        return [row for row in brief["arms"].values() if "run_id" in row]
    return service.prior()["items"]


def prepare_verified(service, arm, graph, paths, seed, policy):
    from expcon.campaign import Campaign
    from expcon.contract.canonical import compute_scientific_design_hash_v2
    from expcon.demo import freeze, route_contract
    from expcon.hashing.digest import sha256_hex

    arms = []
    previous = {}
    for i, path in enumerate(paths):
        name = f"route{i}"
        spec = route_contract(
            service.root, graph, path, policy, name, seed, require_optimal=False
        )
        design = compute_scientific_design_hash_v2(spec)
        if arm == "D" and design in previous:
            continue
        previous[design] = name
        ref = freeze(service, spec)
        arms.append({"id": name, "family": "routes", "experiment": ref})
    if arm == "D":
        plan = {
            "id": "paired",
            "schema_version": 1,
            "max_runs": len(paths),
            "opening_reference": sha256_hex(graph),
            "objective": [arms[-1]["id"]],
            "arms": arms,
        }
        campaign = Campaign(service.root)
        ready = campaign.prepare(plan)
        campaign.register(plan, ready["plan_id"])


def verified(service, arm, i, path, graph, seed):
    from expcon.campaign import Campaign
    from expcon.contract.canonical import compute_scientific_design_hash_v2
    from expcon.demo import execute, finish, route_contract
    from expcon.evidence.comparison import resources

    name = f"route{i}"
    ref = "experiments/" + name
    if arm == "D":
        campaign = Campaign(service.root)
        brief = campaign.inspect("paired")
        if name not in brief["arms"]:
            # A repeated design must map to a specific, already adjudicated arm.
            policy = service.inspect("experiments/route0")["contract"]["evaluation"][
                "review"
            ]
            spec = route_contract(
                service.root, graph, path, policy, name, seed, require_optimal=False
            )
            digest = compute_scientific_design_hash_v2(spec)
            same = [
                row for row in brief["arms"].values() if row["design_hash"] == digest
            ]
            if len(same) != 1 or same[0]["outcome"] not in {
                "SUPPORTED",
                "NOT_SUPPORTED",
                "QUARANTINED",
            }:
                raise ValueError("Unexplained missing arm")
            return {"duplicate_of": same[0]["id"]}
        admission = campaign.run("paired", name)
        if admission["status"] != "COMPLETED":
            raise ValueError(admission)
        run_id = admission["run_id"]
    else:
        run_id = execute(service, ref)
    result = finish(service, ref, run_id)
    timing = resources(service.root, run_id)["stages"][0]
    current = service.result(run_id)
    if not current["adjudication_current"]:
        raise ValueError("Missing current decision")
    if arm == "D":
        selected = Campaign(service.root).inspect("paired")["arms"][name]
        accepted = selected["outcome"] == "SUPPORTED"
    else:
        accepted = current["adjudication"]["scientific_verdict"] == "SUPPORTED"
    return {
        "estimate": result["estimated_saving"],
        "promoted": accepted,
        "producer_seconds": timing["elapsed_seconds"],
        "run_id": run_id,
        "bundle_id": result["bundle_id"],
        "contract_hash": result["contract_hash"],
        "review": result["independent_verification"],
        "verdict": result["scientific_verdict"],
        "observations": result["review"].get("observations"),
        "evidence_id": result["review"]["evidence_id"],
    }


def half(arm, root, seed, first, started):
    """The first worker exits. The second gets no in-memory records from it."""
    graph = world(seed)
    paths = proposals(graph)
    records = []
    previous = []
    service = None
    source = (
        Path(__file__).resolve().parent / "expcon/resources/examples/routes/producer.py"
    )
    if arm in "CD":
        from expcon.demo import prepare
        from expcon.service.controller import ExperimentService

        if first:
            policy = prepare(root, graph)
        service = ExperimentService(root)
        if first:
            prepare_verified(service, arm, graph, paths, seed, policy)
        else:
            previous = history(service, arm)
    elif first:
        root.mkdir()
    elif arm == "B":
        previous = [
            json.loads(line) for line in (root / "log.jsonl").read_text().splitlines()
        ]
    recovered = False
    if not first:
        if arm == "B":
            recovered = (
                len(previous) == 1
                and previous[0]["path"] == paths[0]
                and previous[0]["promoted"] is True
            )
        elif arm in "CD":
            recovered = len(previous) == 1 and previous[0]["outcome"] == "QUARANTINED"
    for i in [0] if first else range(1, len(paths)):
        path = paths[i]
        if arm == "B" and (
            same := next((p for p in previous if p["path"] == path), None)
        ):
            outcome = {"duplicate_of": same["id"]}
        elif arm in "AB":
            outcome = direct(source, graph, path)
        else:
            outcome = verified(service, arm, i, path, graph, seed)
        record = {"id": f"route{i}", "path": path, **outcome}
        if arm == "B":
            with (root / "log.jsonl").open("a") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            previous.append(record.copy())
        record["elapsed_seconds"] = time.monotonic() - started
        records.append(record)
    if arm == "D":
        from expcon.campaign import Campaign

        Campaign(root).checkpoint("paired")
    return {"rows": records, "recovered": recovered}


def retained(root, arm, rows):
    if arm == "A":
        return []
    if arm == "B":
        saved = [
            json.loads(line) for line in (root / "log.jsonl").read_text().splitlines()
        ]
        return [
            row["id"]
            for row in saved
            if "duplicate_of" not in row
            and row
            == {
                k: v
                for k, v in rows[int(row["id"][5:])].items()
                if k != "elapsed_seconds"
            }
        ]
    from expcon.service.controller import ExperimentService
    from expcon.evidence.collection import locate_evidence

    service = ExperimentService(root)
    items = []
    for row in rows:
        if "run_id" not in row:
            continue
        run = service.lifecycle.load_run(row["run_id"])
        current = service.result(run.run_id)
        evidence = locate_evidence(root, run)
        route = json.loads((evidence / "outputs/route.json").read_text())["path"]
        estimate = json.loads((evidence / "outputs/metrics.json").read_text())[
            "estimated_saving"
        ]
        if (
            current["adjudication_current"]
            and route == row["path"]
            and estimate == row["estimate"]
            and current["adjudication"]["scientific_verdict"] == row["verdict"]
            and current["verification"]["evidence_id"] == row["evidence_id"]
        ):
            items.append(row["id"])
    return items


def block(bundle, output):
    contract = json.loads((bundle / "resolved_contract.json").read_text())
    parameters = contract["scientific_parameters"]
    seed = parameters["seed"]
    study = parameters["protocol"]
    order = list("ABCD")
    random.Random(seed + 8100).shuffle(order)
    trace = {"seed": seed, "order": order, "arms": {}}
    nested = output.parents[1] / "controller-workspaces"
    nested.mkdir()
    for arm in order:
        root = nested / arm
        baseline_cpu = cpu_seconds()
        start = time.monotonic()
        rows = []
        for phase in ("first", "second"):
            elapsed = time.monotonic() - start
            result = subprocess.run(
                [
                    sys.executable,
                    str(bundle / "source/driver.py"),
                    arm,
                    str(root),
                    str(seed),
                    phase,
                    str(start),
                ],
                capture_output=True,
                text=True,
                timeout=max(0.01, study["max_wall_seconds_per_arm"] - elapsed),
            )
            if result.returncode:
                raise RuntimeError(result.stderr)
            observed = json.loads(result.stdout)
            rows.extend(observed["rows"])
        elapsed = time.monotonic() - start
        usage = cpu_seconds() - baseline_cpu
        trace["arms"][arm] = {
            "rows": rows,
            "recovered": observed["recovered"],
            "cpu_seconds": usage,
            "wall_seconds": elapsed,
            "human_interventions": 0,
            "logical_storage_bytes": sum(
                p.stat().st_size
                for p in root.rglob("*")
                if p.is_file() and not p.is_symlink()
            ),
        }
        write(output / "trace.json", trace)
    # Outside the measured controllers. Compare persisted records to the external transcript.
    for arm, record in trace["arms"].items():
        record["retained"] = retained(nested / arm, arm, record["rows"])
    write(output / "trace.json", trace)
    with zipfile.ZipFile(
        output / "records.zip", "x", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for path in sorted(nested.rglob("*")):
            if path.is_file() and not path.is_symlink():
                archive.write(path, path.relative_to(nested).as_posix())
    write(output / "metrics.json", {"completed_arms": len(trace["arms"])})


if __name__ == "__main__":
    if sys.argv[1] in {"A", "B", "C", "D"}:
        print(
            json.dumps(
                half(
                    sys.argv[1],
                    Path(sys.argv[2]),
                    int(sys.argv[3]),
                    sys.argv[4] == "first",
                    float(sys.argv[5]),
                )
            )
        )
    else:
        block(
            Path(sys.argv[sys.argv.index("--bundle-root") + 1]),
            Path(sys.argv[sys.argv.index("--output-root") + 1]),
        )
