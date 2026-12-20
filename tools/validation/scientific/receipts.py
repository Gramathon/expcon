"""Read the selected packing records as data. Never follow paths back to the producer."""

import hashlib
import json
import re
from itertools import groupby
from pathlib import Path

from oracle import canonical, exact, require

SPEC = Path(__file__).resolve().parent / "v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def decode(data):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
        return dict(pairs)

    value = json.loads(data, object_pairs_hook=unique)
    canonical(value)  # reject non-finite numbers including exponent overflow
    return value


def read(path):
    return decode(path.read_bytes())


def inventory(root):
    files = {}
    for path in root.rglob("*"):
        require(
            not path.is_symlink() and (path.is_dir() or path.is_file()),
            "unexpected file type",
        )
        if path.is_file():
            files[path.relative_to(root).as_posix()] = digest(path)
    return files


def identifier(name, pattern=r"[a-f0-9]{64}"):
    require(isinstance(name, str) and re.fullmatch(pattern, name), "invalid identifier")
    return name


def receipt(folder, meta, kind):
    subdir = {
        "adjudication": "adjudications",
        "review": "reviews",
        "verification": "verification_reports",
    }[kind]
    (path,) = (folder / subdir).glob("*.json")
    exact(
        meta[kind + "_path"],
        f".expcon/runs/{folder.name}/{subdir}/{path.name}",
        kind + " path",
    )
    exact(digest(path), meta[kind + "_sha256"], kind + " receipt")
    return read(path)


def contract_check(work, arm, run, protocol, results):
    member = {"repeat": "optimise", "corrupt": "optimise"}.get(arm, arm)
    folder = work / ".expcon/runs" / run["run_id"] / "bundle"
    draft = work / "experiments" / (member + "_v001")
    contract = read(folder / "resolved_contract.json")
    cid = sha(canonical(contract))
    require(
        contract["schema_version"] == 2
        and run["experiment_id"] == contract["experiment"]["id"] == member
        and run["contract_hash"] == cid,
        "frozen contract identity",
    )
    exact(contract, read(draft / "EXPERIMENT.yaml"), "draft changed")
    exact(contract, run["metadata"]["frozen_contract"], "recorded contract")
    lock = read(folder / "contract.lock.json")
    exact(lock, run["metadata"]["frozen_lock"], "recorded lock")
    exact(lock, read(draft / "contract.lock.json"), "experiment lock")
    bundle = read(folder / "bundle_manifest.json")
    content = bundle["bundle_content"]
    identity = sha(canonical({"algorithm": "expcon-bundle-v3", "content": content}))
    require(
        identity
        == bundle["bundle_id"]
        == lock["identity"]["bundle_id"]
        == run["bundle_id"]
        and lock["contract_hash"]
        == bundle["contract_hash"]
        == content["contract_hash"]
        == cid
        and bundle["bundle_identity_algorithm"]
        == contract["bundle_identity_algorithm"]
        == "expcon-bundle-v3",
        "bundle or lock binding",
    )
    files = inventory(folder)
    exact(
        {
            name: pin
            for name, pin in files.items()
            if name not in ("bundle_manifest.json", "hashes.json")
        },
        {item["relative_path"]: item["sha256"] for item in bundle["files"]},
        "bundle inventory",
    )
    payload = {
        "runner/scripts/run_experiment.py": digest(SPEC / "pack.py"),
        "dependency.lock": digest(work / "uv.lock"),
    }
    exact(content["payload_files"], payload, "frozen runner inputs")
    for path, pin in payload.items():
        exact(files[path], pin, path)
    require(
        digest(SPEC / "confirmation.json") not in files.values(),
        "exposed confirmation tariff",
    )
    exact(contract["hypothesis"]["statement"], protocol["hypothesis"], "hypothesis")
    exact(
        contract["outputs"],
        {"required": ["metrics.json", "packing.json"]},
        "required outputs",
    )
    exact(
        contract["execution"],
        {
            "allowed_backends": ["local"],
            "accelerator": {"type": "none"},
            "max_runtime_seconds": 30,
            "stages": [
                {
                    "id": "main",
                    "entrypoint": "scripts/run_experiment.py",
                    "requires": [],
                }
            ],
        },
        "frozen execution",
    )
    exact(
        contract["environment"]["distribution_versions"],
        results["distributions"],
        "locked versions",
    )
    method = "optimise" if member in ("transfer", "disagreement") else member
    exact(
        contract["scientific_parameters"],
        {"method": method, "order": read(SPEC / "development.json")["domestic"]},
        "algorithm inputs",
    )
    names = ["arithmetic", "resources"] + (["tare"] if member == "disagreement" else [])
    pins = [
        {"id": name, "version": "v1", "sha256": digest(SPEC / f"{name}.py")}
        for name in names
    ]
    parts = ["development"] + (["confirmation"] if member == "transfer" else [])
    fixtures = [
        {"id": name, "partition": name, "sha256": digest(SPEC / f"{name}.json")}
        for name in parts
    ]
    policy = {
        "protocol": "expcon-review-v1",
        "policy": "unanimous",
        "study": "prospective" if member == "transfer" else "exploratory",
        "evidence_kind": "exact_witness",
        "artifacts": ["packing.json"],
        "fixtures": fixtures,
        "verifiers": pins,
        "proxies": ["quoted_saving"],
        "gates": ["peak_weight"],
    }
    exact(
        contract["evaluation"],
        {
            "primary_metric": "minimum_saving",
            "acceptance": protocol["acceptance"],
            "review": policy,
        },
        "registered acceptance and review",
    )
    if arm != "corrupt":
        trust = work / ".expcon/trust"
        for pin in pins:
            exact(
                digest(trust / "verifiers" / pin["id"] / "v1.py"),
                pin["sha256"],
                "installed reviewer",
            )
        for f in fixtures:
            exact(
                digest(trust / "fixtures" / (f["sha256"] + ".json")),
                f["sha256"],
                "installed fixture",
            )
    return policy


def selected(work, arm, row, protocol, results):
    """Recover the run through the journal, its frozen bundle and the selected seal."""
    damaged = arm == "corrupt"
    run_id = identifier(row["run_id"], r"run-(?:[a-f0-9]{32}|[a-z]+-[a-f0-9]{8})")
    folder = work / ".expcon/runs" / run_id
    run = read(folder / "run.json")
    meta = run["metadata"]
    journal = [read(p)["record"] for p in sorted((folder / "journal").glob("*.json"))]
    exact(journal[-1], run, "journal head")
    steps = [
        "CREATED",
        "CONTRACT_VERIFIED",
        "BACKEND_SELECTED",
        "DATA_VERIFIED",
        "STAGE_STARTED",
        "STAGE_COMPLETED",
        "RESULTS_AVAILABLE",
        "EVIDENCE_FETCHED",
    ]
    steps += ["EVIDENCE_INVALID"] if damaged else ["EVIDENCE_VERIFIED", "ADJUDICATED"]
    exact(
        [state for state, _ in groupby(r["state"] for r in journal)], steps, "lifecycle"
    )
    exact(
        [r["revision"] for r in journal],
        list(range(1, len(journal) + 1)),
        "journal sequence",
    )
    require(all(r["run_id"] == run_id for r in journal), "journal ownership")
    require(
        run["state"] == steps[-1]
        and run["backend"] == "local"
        and run["run_id"] == run_id,
        "selected run",
    )
    policy = contract_check(work, arm, run, protocol, results)
    (evidence,) = (folder / "evidence_versions").iterdir()
    require(
        Path(meta["evidence_path"]).parts[-5:]
        == (".expcon", "runs", run_id, "evidence_versions", evidence.name),
        "selected evidence",
    )
    manifest = read(evidence / "evidence_manifest.json")
    identifier(manifest["evidence_id"], rf"ev-{run_id}-[a-f0-9]{{32}}")
    exact(manifest["evidence_algorithm"], "expcon-evidence-v2", "evidence format")
    seal = {
        "evidence_id": manifest["evidence_id"],
        "manifest_sha256": digest(evidence / "evidence_manifest.json"),
    }
    exact(meta["evidence_seals"], [seal], "evidence seal")
    for field in ("run_id", "experiment_id", "bundle_id", "contract_hash"):
        exact(manifest[field], run[field], field)
    files = inventory(evidence)
    files.pop("evidence_manifest.json")
    exact(files.pop("hashes.json"), manifest["hashes_sha256"], "inventory seal")
    expected = read(evidence / "hashes.json")["files"]
    exact(sorted(files), sorted(expected), "evidence file set")
    differences = [name for name in files if files[name] != expected[name]]
    exact(
        differences,
        ["outputs/packing.json"] if damaged else [],
        "evidence mismatch set",
    )
    exact(
        read(evidence / "resolved_contract.json"),
        meta["frozen_contract"],
        "selected contract",
    )
    env = read(evidence / "environment.json")
    exact(env, meta["environment"], "recorded runtime")
    exact(env["installed_distributions"], results["distributions"], "installed runtime")
    require(
        env["python_version"] == results["python"]
        and env["distribution_inventory_enforced"] is True,
        "runtime identity",
    )
    result = read(evidence / "results.json")
    (stage,) = result["stages"]
    require(
        result["run_id"] == run_id
        and result["success"] is True
        and stage["success"] is True
        and stage["stage_id"] == "main",
        "completed workload",
    )
    for name in ("packing.json", "metrics.json"):
        for base in ("stages/main", "artifacts", "outputs/stages/main"):
            exact(
                files[f"{base}/{name}"],
                expected[f"outputs/{name}"],
                "stage output binding",
            )
    verification = receipt(folder, meta, "verification")
    verdict = receipt(folder, meta, "adjudication")
    detail = verdict["details"]
    require(
        verification["verified"] is not damaged
        and verification["status"] == ("FAIL" if damaged else "PASS")
        and detail["eligible"] is not damaged
        and verdict["evidence_valid"] is not damaged,
        "evidence admission",
    )
    review = detail["review"]
    if damaged:
        require(
            "CONTENT_HASH_MISMATCH: outputs/packing.json" in verification["errors"]
            and "review_path" not in meta
            and not (folder / "reviews").exists(),
            "corruption diagnosis",
        )
        exact(
            review,
            {"status": "BLOCKED", "reasons": ["VERIFIED_EVIDENCE_REQUIRED"]},
            "blocked review",
        )
    else:
        exact(receipt(folder, meta, "review"), review, "adjudicated review")
        request = {
            "protocol": policy["protocol"],
            "fixtures": {
                f["id"]: {
                    "partition": f["partition"],
                    "cases": read(SPEC / (f["id"] + ".json")),
                }
                for f in policy["fixtures"]
            },
            "parameters": meta["frozen_contract"]["scientific_parameters"],
            "artifacts": {"packing.json": read(evidence / "outputs/packing.json")},
        }
        exact(sha(canonical(request)), review["inputs_sha256"], "review inputs")
        exact(review["study"], policy["study"], "study partition")
    binding = {k: run[k] for k in ("run_id", "contract_hash", "bundle_id")}
    binding["evidence_id"] = manifest["evidence_id"]
    require(
        verification["evidence_id"] == binding["evidence_id"],
        "verified evidence reference",
    )
    for k, value in binding.items():
        exact(verdict[k] if k == "run_id" else detail[k], value, "decision " + k)
        if not damaged:
            exact(review[k], value, "review " + k)
    return run, evidence, binding, policy, verification, verdict


def campaign(root, protocol, data):
    """Independently reconstruct sequential eligibility and validate archive content."""
    plan = {
        **protocol["campaign"],
        "opening_reference": digest(SPEC / "development.json"),
    }
    state = root / "workspace/.expcon"
    study = state / "campaigns" / plan["id"]
    reg = read(study / "registration.json")
    exact(reg["plan"], plan, "registered plan")
    exact(read(root / "workspace/plan.json"), plan, "proposed plan")
    plan_id = sha(canonical({"plan": plan, "identities": reg["identities"]}))
    exact(reg["plan_id"], plan_id, "plan identity")
    sequence = [a["id"] for a in plan["arms"]]
    for arm in sequence:
        row = data["arms"][arm]
        reservation = read(study / "attempts" / (arm + ".json"))
        exact(
            reservation,
            {
                "arm": arm,
                "family": "packing",
                "id": plan["id"],
                "plan_id": plan_id,
                "run_id": row["run_id"],
            },
            "registered attempt",
        )
        record = read(state / "runs" / row["run_id"] / "run.json")
        exact(record["metadata"]["campaign"], reservation, "campaign run binding")
        identity = reg["identities"][arm]
        for key in ("bundle_id", "contract_hash"):
            exact(identity[key], row[key], "campaign identity")
        exact(identity["acceptance"], protocol["acceptance"], "campaign rule")
    require(len(data["checkpoints"]) == len(sequence) + 1, "checkpoint count")
    for step, key in enumerate(data["checkpoints"]):
        cp = read(study / "checkpoints" / (identifier(key) + ".json"))
        require(
            sha(canonical(cp)) == key and cp["plan_id"] == plan_id, "checkpoint binding"
        )
        require(
            cp["attempts"] == step and cp["remaining"] == plan["max_runs"] - step,
            "campaign budget",
        )
        exact(cp["eligible"], sequence[step : step + 1], "conditional continuation")
        for index, name in enumerate(sequence):
            arm = cp["arms"][name]
            row = data["arms"][name]
            if index < step:
                require(
                    arm["run_id"] == row["run_id"]
                    and arm["evidence_id"] == row["evidence_id"]
                    and arm["outcome"] == row["scientific_verdict"],
                    "checkpoint outcome",
                )
            else:
                exact(
                    arm["outcome"],
                    "READY" if index == step else "WAITING",
                    "prerequisite",
                )
        exact(
            cp["decision"],
            "CONTINUE" if step < len(sequence) else "STOP_BUDGET",
            "promotion",
        )
        exact(cp["closing_runs"], [], "unearned promotion")
    archive = state / "archive"
    saved = data["archive"]
    key = identifier(saved["archive_id"])
    manifest = read(archive / "manifests" / (key + ".json"))
    source = state / "runs" / data["arms"]["optimise"]["run_id"]
    require(
        sha(canonical(manifest)) == key
        and manifest["run_id"] == source.name
        and manifest["evidence_id"] == data["arms"]["optimise"]["evidence_id"],
        "archive identity",
    )
    originals = inventory(source)
    stored = inventory(archive / "objects")
    require(
        len(originals) == saved["unchanged_files"] and saved["repeat_bytes"] == 0,
        "repeated export",
    )
    by_name = {
        **originals,
        **{
            prefix + "/" + name: value
            for prefix in ("campaigns", "trust")
            for name, value in inventory(state / prefix).items()
        },
    }
    preserved = (
        "bundle/",
        "evidence_versions/",
        "journal/",
        "adjudications/",
        "reviews/",
        "verification_reports/",
    )
    require(
        {name for name in originals if name.startswith(preserved)}
        <= manifest["files"].keys(),
        "incomplete archive",
    )
    unique = set()
    for name, ref in manifest["files"].items():
        pin = identifier(ref["sha256"])
        # Match only paths in the inventories, never open paths supplied by a manifest.
        require(
            stored[pin] == by_name[name] == pin
            and (archive / "objects" / pin).stat().st_size == ref["bytes"],
            "preserved source",
        )
        unique.add(pin)
    require(
        unique == stored.keys()
        and saved["new_bytes"] > 0
        and sum((archive / "objects" / key).stat().st_size for key in unique)
        == saved["new_bytes"],
        "archive accounting",
    )
    return {
        "plan_id": plan_id,
        "decision": cp["decision"],
        "checkpoints": len(data["checkpoints"]),
        "new_bytes": saved["new_bytes"],
        "repeat_bytes": saved["repeat_bytes"],
    }
