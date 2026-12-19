"""A negative control, a conditional intervention and a registered replication."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from expcon import __version__
from expcon.campaign import Campaign
from expcon.demo import GRAPH, finish, freeze, prepare, route_contract
from expcon.evidence.archive import export_run, verify_archive
from expcon.evidence.comparison import compare
from expcon.hashing.digest import file_sha256, sha256_hex
from expcon.util.json_io import atomic_json


def run(root: Path):
    policy = prepare(root, GRAPH)
    study = Campaign(root)
    control = freeze(
        study.service, route_contract(root, GRAPH, [0, 5], policy, "direct")
    )
    alternative = freeze(
        study.service,
        route_contract(root, GRAPH, [0, 2, 3, 4, 5], policy, "alternative"),
    )
    plan = {
        "id": "route_study",
        "schema_version": 1,
        "opening_reference": sha256_hex(GRAPH),
        "max_runs": 3,
        "objective": ["intervention", "replication"],
        "arms": [
            {"id": "control", "experiment": control, "family": "routes"},
            {
                "id": "intervention",
                "control": "control",
                "requires": {"control": "NOT_SUPPORTED"},
                "experiment": alternative,
                "family": "routes",
            },
            {
                "id": "replication",
                "replicate_of": "intervention",
                "requires": {"intervention": "SUPPORTED"},
                "experiment": alternative,
                "family": "routes",
            },
        ],
    }
    atomic_json(root / "plan.json", plan, replace=False)
    reviewed = study.prepare(plan)
    study.register(plan, reviewed["plan_id"])
    checkpoints = []
    ids = []
    archives = []
    for arm in plan["arms"]:
        # No controller instance or in-memory run record is reused.
        study = Campaign(root)
        current = study.inspect(plan["id"])
        if current["eligible"] != [arm["id"]]:
            raise ValueError("Unexpected eligible arms")
        run_id = study.run(plan["id"], arm["id"])["run_id"]
        ref = arm["experiment"]
        result = finish(study.service, ref, run_id)
        ids.append(run_id)
        checkpoint = study.checkpoint(plan["id"])
        checkpoints.append(
            {
                "arm": arm["id"],
                "run_id": run_id,
                "outcome": checkpoint["arms"][arm["id"]]["outcome"],
                "decision": checkpoint["decision"],
                "remaining": checkpoint["remaining"],
                "checkpoint_id": checkpoint["checkpoint_id"],
                "evidence_id": result["review"]["evidence_id"],
            }
        )
        directory = study.service.lifecycle.run_dir(run_id)

        def inventory():
            return {
                p.relative_to(directory): file_sha256(p)
                for p in directory.rglob("*")
                if p.is_file()
            }

        before = inventory()
        study.service.validate(ref)
        first = export_run(root, run_id)
        study.service.validate(ref)
        second = export_run(root, run_id)
        study.service.validate(ref)
        verify_archive(root, first["archive_id"])
        if (
            first["archive_id"] != second["archive_id"]
            or second["new_payload_bytes"] != 0
            or inventory() != before
        ):
            raise ValueError("Export changed the source or duplicated content")
        archives.append(
            {
                **first,
                "repeat_bytes": second["new_payload_bytes"],
                "source_files_unchanged": len(before),
            }
        )
    if [c["outcome"] for c in checkpoints] != [
        "NOT_SUPPORTED",
        "SUPPORTED",
        "SUPPORTED",
    ] or checkpoints[-1]["decision"] != "PROMOTE":
        raise ValueError("Unexpected decision sequence")
    study.service.validate(control)
    study.service.validate(alternative)
    changed = compare(root, ids[0], ids[1], "route.json")
    study.service.validate(alternative)
    replay = compare(root, ids[1], ids[2], "route.json")
    if changed["byte_equivalent"] or not all(
        replay[k]
        for k in (
            "byte_equivalent",
            "distinct_run_ids",
            "same_bundle",
            "same_environment",
        )
    ):
        raise ValueError("Output comparison failed")
    archive = root / ".expcon/archive"
    # Include manifests and report allocated bytes separately from logical lengths.
    payload = sum(p.stat().st_size for p in (archive / "objects").iterdir())
    manifests = sum(a["manifest_bytes"] for a in archives)
    if payload != sum(a["new_payload_bytes"] for a in archives):
        raise ValueError("Archive byte accounting failed")
    result = {
        "version": __version__,
        "script_sha256": file_sha256(Path(__file__)),
        "plan_id": reviewed["plan_id"],
        "checkpoints": checkpoints,
        "archives": archives,
        "bytes": {
            "logical_file_references": sum(a["logical_bytes"] for a in archives),
            "unique_payload": payload,
            "manifests": manifests,
            "archive_file_blocks": sum(
                p.stat().st_blocks * 512 for p in archive.rglob("*") if p.is_file()
            ),
        },
        "control_byte_equivalent": changed["byte_equivalent"],
        "replication": {
            k: replay[k]
            for k in (
                "byte_equivalent",
                "distinct_run_ids",
                "same_bundle",
                "same_design",
                "same_environment",
                "scope",
            )
        },
        "limits": {
            k: replay["candidate"]["runtime"][k]
            for k in (
                "physical_execution",
                "performance_improvement",
                "operational_readiness",
            )
        },
        "status": "PASS",
    }
    atomic_json(root / "public-summary.json", result, replace=False)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    print(json.dumps(run(parser.parse_args().workspace.resolve()), indent=2))
