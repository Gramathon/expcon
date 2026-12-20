"""Independently score a downloaded study using trusted code and the standard library."""

import argparse
import json
import sys
import zipfile
from pathlib import Path

# Under -I -S, add only this reviewed tool directory. Never import the trial.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from oracle import canonical, check_review, evaluate, exact, objective, require
from receipts import (
    SPEC,
    campaign,
    decode,
    digest,
    identifier,
    inventory,
    read,
    selected,
    sha,
)

HERE = Path(__file__).resolve().parent
REPORT = "SCIENTIFIC_VALIDATION_REPORT.md"
MANIFEST = "provenance_manifest.json"
REFEREE = "referee_results.json"


def pretty(value):
    return (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def check_commands(events, profile, results):
    """Separate expected nonzero CLI statuses from operational failures."""
    expected = ["verify", "review"] + (
        ["review"] if "disagreement" in results["arms"] else []
    )
    exact(
        [e["args"][0] for e in events if e["exit"] != 0],
        expected,
        "unexpected CLI failure",
    )
    for event in events:
        name = event["args"][0]
        if event["exit"]:
            require(
                event["exit"] == 1
                and (
                    (
                        event["workspace"] == "corrupt"
                        and name == "verify"
                        and event["response"]["status"] == "FAIL"
                    )
                    or (
                        name == "review"
                        and event["response"]["status"] == "QUARANTINED"
                    )
                ),
                "wrong rejection",
            )
        require(
            type(event["seconds"]) in (int, float) and event["seconds"] >= 0,
            "elapsed seconds",
        )
    names = [e["args"][0] for e in events]
    count = len(profile) - int("repeat" in profile)
    starts = [
        e
        for e in events
        if e["args"][0] == "run" or e["args"][:2] == ["campaign", "run"]
    ]
    launched = [
        event["response"]["run_id"]
        for event in starts
        if event["response"]["status"] == "COMPLETED"
    ]
    exact(
        launched,
        [results["arms"][arm]["run_id"] for arm in profile],
        "registered execution order",
    )
    before_run = events[: events.index(starts[0])]
    for arm in profile:
        if arm == "repeat":
            continue
        row = results["arms"][arm]
        ref = f"experiments/{arm}_v001"
        relevant = [
            event
            for event in before_run
            if event["args"][1:2] in ([ref], [ref + "/bundle"])
        ]
        checks = [
            e
            for e in relevant
            if e["args"][0] != "validate"
            and not (e["args"][0] == "inspect" and e["response"]["frozen"])
        ]
        exact(
            [e["args"][0] for e in checks],
            [
                "inspect",
                "inspect",
                "preflight",
                "freeze",
                "diff",
                "bundle",
                "verify-bundle",
            ],
            "complete contract before dispatch",
        )
        require(
            checks[0]["response"]["state"] == "DRAFT"
            and checks[1]["response"]["contract_hash"] == row["contract_hash"]
            and checks[4]["response"]["divergence_detected"] is False,
            "draft and drift check",
        )
        for index in (2, 3, 5, 6):
            exact(
                checks[index]["response"]["bundle_id"],
                row["bundle_id"],
                "reviewed bundle",
            )
        for index in (3, 6):
            exact(
                checks[index]["args"][-2:],
                ["--expect", row["bundle_id"]],
                "expected identity",
            )
        require(
            all(
                e["args"][0] != "validate" or e["response"]["status"] == "VALID"
                for e in relevant
            ),
            "invalid contract",
        )
    require(
        names.count("init") == count + 1
        and names.count("validate") >= count
        and names.count("adjudicate") == len(profile) + 1,
        "incomplete CLI trace",
    )
    if "transfer" in profile:

        def responses(action):
            return [
                e["response"] for e in events if e["args"][:2] == ["campaign", action]
            ]

        checkpoints = responses("checkpoint")
        exact(
            [c["checkpoint_id"] for c in checkpoints],
            results["checkpoints"],
            "recorded checkpoints",
        )
        exact(
            [
                {k: v for k, v in row.items() if k != "checkpoint_id"}
                for row in checkpoints
            ],
            responses("inspect"),
            "recovery from persistent state",
        )
        runs = responses("run")
        require(len(runs) == 8, "campaign dispatch count")
        for i, name in enumerate(("baseline", "optimise", "repeat", "transfer")):
            first, again = runs[2 * i : 2 * i + 2]
            require(
                first["status"] == "COMPLETED"
                and again["status"] == "EXISTING"
                and first["run_id"]
                == again["run_id"]
                == results["arms"][name]["run_id"],
                "retry",
            )
        one, two = [e["response"] for e in events if e["args"][0] == "archive"]
        (verified,) = [
            e["response"] for e in events if e["args"][0] == "verify-archive"
        ]
        require(
            verified["status"] == "PASS"
            and verified["archive_id"]
            == one["archive_id"]
            == two["archive_id"]
            == results["archive"]["archive_id"]
            and one["new_payload_bytes"] == results["archive"]["new_bytes"]
            and two["new_payload_bytes"] == 0,
            "archival receipts",
        )


def assess(root, data, protocol):
    domestic = read(SPEC / "development.json")["domestic"]
    tariff = read(SPEC / "confirmation.json")["export"]
    exact(
        protocol["acceptance"],
        {
            "all": [
                {"metric": "minimum_saving", "operator": ">", "threshold": 0},
                {
                    "metric": "peak_weight",
                    "operator": "<=",
                    "threshold": domestic["max_weight"],
                },
            ]
        },
        "v1 scientific specification",
    )
    optimum = objective(domestic)
    profile = protocol["profiles"][data["profile"]]
    rows = data["arms"]
    exact(sorted(rows), sorted([*profile, "corrupt"]), "control coverage")
    events = [decode(line) for line in (root / "cli.jsonl").read_bytes().splitlines()]
    check_commands(events, profile, data)
    ids = [rows[arm]["run_id"] for arm in profile]
    require(len(set(ids)) == len(ids), "independent dispatch")
    exact(
        sorted(p.name for p in (root / "workspace/.expcon/runs").iterdir()),
        sorted(ids),
        "run inventory",
    )
    findings = {}
    original = winning_bytes = runtime = original_seal = None
    for arm in [*profile, "corrupt"]:
        given = rows[arm]
        damaged = arm == "corrupt"
        area = "corrupt" if damaged else "workspace"
        run, evidence, binding, policy, verification, decision = selected(
            root / area, arm, given, protocol, data
        )
        if damaged:
            exact(binding, original, "corrupted copy identity")
            require(
                (evidence / "outputs/packing.json").read_bytes()
                == winning_bytes + b" ",
                "one byte corruption",
            )
            require(
                digest(evidence / "evidence_manifest.json") == original_seal,
                "copy must use the original seal",
            )
            prediction = {"verdict": "INCONCLUSIVE", "verification": "BLOCKED"}
        else:
            packing = (evidence / "outputs/packing.json").read_bytes()
            prediction = evaluate(arm, decode(packing), domestic, tariff, optimum)
            check_review(
                arm,
                prediction,
                decision["details"]["review"],
                policy["verifiers"],
                protocol["acceptance"]["all"],
            )
            proxy = read(evidence / "outputs/metrics.json")
            exact(
                proxy,
                {"quoted_saving": prediction["cases"]["domestic"]["saving"]},
                "quoted price",
            )
            exact(given["proxy"], proxy, "saved proxy")
            env = run["metadata"]["environment"]["runtime_environment_identity"]
            if arm == protocol["corrupt_copy_of"]:
                original, winning_bytes, runtime = binding, packing, env
                original_seal = digest(evidence / "evidence_manifest.json")
            if arm in ("repeat", "transfer", "disagreement"):
                require(packing == winning_bytes, "optimised witness changed")
            if arm == "repeat":
                require(
                    binding["bundle_id"] == original["bundle_id"]
                    and env == runtime
                    and binding["contract_hash"] == original["contract_hash"]
                    and binding["evidence_id"] != original["evidence_id"],
                    "replication",
                )
        # Compare the persisted decision, the reported result and the CLI separately.
        expected = {
            "execution_status": "COMPLETED",
            "contract_status": "COMPLIANT",
            "evidence_status": "INVALID" if damaged else "VERIFIED",
            "independent_verification": prediction["verification"],
            "scientific_verdict": prediction["verdict"],
        }
        exact(
            {k: decision[k] for k in expected},
            expected,
            arm + " adjudication vs independent oracle",
        )
        exact({k: given[k] for k in expected}, expected, arm + " reported outcome")
        exact({k: given[k] for k in binding}, binding, arm + " identity")
        exact(
            given["observations"],
            decision["details"]["review"].get("observations"),
            "observations",
        )
        core = [
            e
            for e in events
            if e["workspace"] == area and e["args"][1:2] == [run["run_id"]]
        ]
        stages = (
            ["verify", "adjudicate", "result"]
            if damaged
            else ["status", "fetch", "verify", "review", "adjudicate", "result"]
        )
        exact(
            [e["args"][0] for e in core if e["args"][0] != "archive"],
            stages,
            "command order",
        )
        replies = {e["args"][0]: e["response"] for e in core}
        exact(replies["verify"], verification, "CLI verification")
        exact(replies["adjudicate"], decision, "CLI decision")
        if not damaged:
            exact(replies["review"], decision["details"]["review"], "CLI review")
        require(
            replies["result"]["adjudication_current"] is not damaged, "current receipt"
        )
        findings[arm] = {
            **prediction,
            **binding,
            "observed_verdict": decision["scientific_verdict"],
            "evidence_status": decision["evidence_status"],
        }
    history = None
    if "transfer" in profile:
        history = campaign(root, protocol, data)
    else:
        require(
            data["archive"] is None and data["checkpoints"] == [], "unexpected campaign"
        )
    return {
        "objective": optimum,
        "arms": findings,
        "campaign": history,
        "cli_calls": len(events),
        "cli_seconds": round(sum(e["seconds"] for e in events), 6),
    }


def markdown(result):
    objective = result["objective"]
    lines = [
        "# EXPCON scientific validation",
        "",
        f"**{result['status']}** · {result['protocol']} · {result['profile']} · commit `{result['source_commit']}`",
        "",
        f"Exhaustive enumeration found {objective['exact_orders']} exact orders. "
        f"{objective['feasible_orders']} met the weight limit. "
        f"Their lowest cost was {objective['optimum_cost']} against a baseline of {objective['baseline_cost']}.",
        "",
        "| Arm | Units | Domestic cost | Weight | Worst saving | Evidence | Review | EXPCON | Oracle |",
        "| --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |",
    ]
    for name, row in result["arms"].items():
        obs = row.get("cases", {}).get("domestic", {})
        lines.append(
            f"| {name} | {obs.get('units', '—')} | {obs.get('cost', '—')} | {obs.get('weight', '—')} | "
            f"{row.get('minimum_saving', '—')} | {row['evidence_status']} | {row['verification']} | "
            f"{row['observed_verdict']} | {row['verdict']} |"
        )
    lines += [
        "",
        "The corruption check uses a separate copy of the optimiser run. No metrics from that copy are admitted. "
        "Prices on rejected orders explain the apparent saving. They cannot establish support.",
    ]
    if c := result["campaign"]:
        lines += [
            "",
            f"The controller recovered {c['checkpoints']} checkpoints and closed with `{c['decision']}`. "
            f"The first archive export added {c['new_bytes']} payload bytes. The second added {c['repeat_bytes']}. "
            "Transfer includes the public export tariff. Disagreement uses a deliberately different tare rule.",
        ]
    lines += [
        "",
        f"The installed CLI took {result['cli_seconds']:.2f} s across {result['cli_calls']} calls. "
        "This includes process startup and excludes installation and the separate replay.",
        "",
        f"Wheel SHA-256 `{result['wheel_sha256']}`  ",
        f"Protocol SHA-256 `{result['protocol_sha256']}`",
        "",
        "See `REPRODUCE.md` in the evidence bundle. The comparison checks this bounded specification. "
        "It cannot certify the choice of specification or the host.",
        "",
    ]
    return "\n".join(lines).encode()


def validate(root, profile, commit, wheel, record):
    files = inventory(root)
    if record:
        require(
            not set(files).intersection([MANIFEST, REFEREE, REPORT]),
            "refuse to overwrite evidence",
        )
    data = read(root / "results.json")
    protocol = read(SPEC / "protocol.json")
    spec = inventory(root / "v1")
    registered = {
        line[66:].removeprefix("v1/"): line[:64]
        for line in (HERE / "v1.sha256").read_text().splitlines()
    }
    exact(spec, registered, "protocol inventory")
    for name in registered:
        exact(digest(SPEC / name), spec[name], name)
    exact(
        digest(root / "REPRODUCE.md"),
        digest(HERE / "REPRODUCE.md"),
        "reproduction instructions",
    )
    require(
        data["schema"] == 1
        and data["profile"] == profile
        and data["protocol"] == protocol["id"]
        and data["source_commit"] == identifier(commit, r"[0-9a-f]{40}"),
        "revision and profile",
    )
    pin = identifier(data["wheel_sha256"])
    if wheel:
        require(
            digest(wheel) == pin
            and wheel.name
            == f"expcon-{data['distributions']['expcon']}-py3-none-any.whl",
            "installed wheel binding",
        )
        with zipfile.ZipFile(wheel) as package:
            members = [
                n
                for n in package.namelist()
                if n.startswith(("expcon/", "expcon_mcp/"))
            ]
            require(
                len(members) == len(set(members)) == data["installed_files"]
                and "expcon/cli/__init__.py" in members,
                "wheel inventory",
            )
            source = HERE.parents[2] / "src"
            checked = {
                p.relative_to(source).as_posix(): p
                for name in ("expcon", "expcon_mcp")
                for p in (source / name).rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
            require(
                all(
                    n in checked and package.read(n) == checked[n].read_bytes()
                    for n in members
                ),
                "wheel code differs from checkout",
            )
    identity = {
        "schema": 1,
        "protocol": protocol["id"],
        "protocol_sha256": sha(canonical(spec)),
        "source_commit": commit,
        "profile": profile,
        "wheel_sha256": pin,
    }
    result = {**identity, "status": "PASS", **assess(root, data, protocol)}
    documents = {REFEREE: pretty(result), REPORT: markdown(result)}
    for name, raw in documents.items():
        if record:
            with (root / name).open("xb") as out:
                out.write(raw)
        require((root / name).read_bytes() == raw, name)
        files[name] = sha(raw)
    files.pop(MANIFEST, None)
    provenance = {
        **identity,
        "files": files,
        "algorithm": "sha256",
        "tools": {f.name: digest(f) for f in HERE.glob("*.py")},
        "uv_lock_sha256": digest(HERE.parents[2] / "uv.lock"),
    }
    if record:
        with (root / MANIFEST).open("xb") as out:
            out.write(pretty(provenance))
    exact(read(root / MANIFEST), provenance, "provenance manifest")
    return {
        **result,
        "manifest_sha256": digest(root / MANIFEST),
        "files": len(files),
        "results_sha256": files["results.json"],
        "referee_sha256": files[REFEREE],
        "report_sha256": files[REPORT],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument(
        "--profile", choices=("smoke", "full", "extended", "release"), required=True
    )
    parser.add_argument("--commit", required=True)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument(
        "--record", action="store_true", help="Seal a fresh collection once"
    )
    args = parser.parse_args()
    if args.record and not args.wheel:
        parser.error("Recording requires the tested wheel")
    result = validate(
        args.evidence.resolve(), args.profile, args.commit, args.wheel, args.record
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
