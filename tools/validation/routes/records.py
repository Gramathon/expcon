"""Offline cross-check of private nested controller records. Never extract or execute members."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import PurePosixPath


def require(condition):
    if not condition:
        raise ValueError("NESTED_RECORD_MISMATCH")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_run(archive, arm, row):
    run_id = row["run_id"]
    directory = f"{arm}/.expcon/runs/{run_id}/"
    run = json.loads(archive.read(directory + "run.json"))
    require(run["state"] == "ADJUDICATED")
    meta = run["metadata"]
    for key in ("contract_hash", "bundle_id", "run_id"):
        require(run[key] == row[key])
    require(meta["frozen_contract"]["scientific_parameters"]["route"] == row["path"])
    receipts = {}
    for name in ("review", "adjudication", "verification"):
        ref = arm + "/" + meta[name + "_path"]
        require(ref.startswith(directory))
        data = archive.read(ref)
        require(digest(data) == meta[name + "_sha256"])
        receipts[name] = json.loads(data)
    review = receipts["review"]
    verdict = receipts["adjudication"]
    verification = receipts["verification"]
    require(verification["verified"] is True)
    require(verification["evidence_id"] == row["evidence_id"])
    require(review == verdict["details"]["review"])
    require(review["evidence_id"] == row["evidence_id"])
    require(review["status"] == row["review"])
    require(review.get("observations") == row["observations"])
    require(verdict["scientific_verdict"] == row["verdict"])
    require((verdict["scientific_verdict"] == "SUPPORTED") == row["promoted"])
    expected = meta["frozen_contract"]["evaluation"]["review"]["verifiers"]
    require(len(expected) == 2 and len(review["checks"]) == 2)
    for check, pin in zip(review["checks"], expected):
        require(all(check[k] == value for k, value in pin.items()))
        path = f"{arm}/.expcon/trust/verifiers/{pin['id']}/{pin['version']}.py"
        require(digest(archive.read(path)) == pin["sha256"])

    version = PurePosixPath(meta["evidence_path"]).name
    evidence = directory + "evidence_versions/" + version + "/"
    manifest = archive.read(evidence + "evidence_manifest.json")
    require(
        meta["evidence_seals"]
        == [{"evidence_id": row["evidence_id"], "manifest_sha256": digest(manifest)}]
    )
    hashes = archive.read(evidence + "hashes.json")
    require(digest(hashes) == json.loads(manifest)["hashes_sha256"])
    contents = json.loads(hashes)["files"]
    for path, expected_digest in contents.items():
        require(digest(archive.read(evidence + path)) == expected_digest)
    for field, filename, key in (
        ("path", "route.json", "path"),
        ("estimate", "metrics.json", "estimated_saving"),
    ):
        ref = "outputs/" + filename
        require(ref in contents)
        require(json.loads(archive.read(evidence + ref))[key] == row[field])
    if arm == "D":
        ref = f"D/.expcon/campaigns/paired/attempts/{row['id']}.json"
        require(meta["campaign"] == json.loads(archive.read(ref)))
        require(meta["campaign"]["run_id"] == run_id)


def crosscheck(path, trace):
    checked = {}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) <= 10000)
        require(sum(i.file_size for i in archive.infolist()) <= 64 * 1024 * 1024)
        for name in names:
            require(name.startswith(("B/", "C/", "D/")) and ".." not in name.split("/"))
        for arm in "ABCD":
            record = trace["arms"][arm]
            size = sum(
                i.file_size
                for i in archive.infolist()
                if i.filename.startswith(arm + "/")
            )
            require(size == record["logical_storage_bytes"])
            rows = record["rows"]
            if arm == "B":
                saved = [
                    json.loads(line)
                    for line in archive.read("B/log.jsonl").splitlines()
                ]
                require(
                    saved
                    == [
                        {k: v for k, v in row.items() if k != "elapsed_seconds"}
                        for row in rows
                    ]
                )
            retained = []
            for row in rows:
                if arm == "A" or "duplicate_of" in row:
                    continue
                if arm in "CD":
                    inspect_run(archive, arm, row)
                retained.append(row["id"])
            require(retained == record["retained"])
            checked[arm] = len(retained)
    return {"status": "PASS", "retained_checks": checked, "file_count": len(names)}
