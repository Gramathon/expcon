"""Audit the E14 transcript against local inputs. Does not invoke either kernel."""

import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parents[2] / "docs/validation/antt-protocol.md"
SOURCE = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
LOCK = "c8c347f6a3fadb2ff47ae90d5407c86db8d345a13157a2f02df9d7765ea49447"
CASES = {
    "P": None,
    "N": "FRONT_END_REFUSED",
    "S": "TARGET_MISMATCH",
    "H": "FRONT_END_REFUSED",
}


def require(condition, name):
    if not condition:
        raise ValueError(f"E14 mismatch in {name}")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON fields")
    return dict(pairs)


def direct_check(trace, case):
    """Check transcript consistency only. A separate kernel run is required for proof checking."""
    check = trace["check"]
    if case in ("N", "H"):
        info = check["stdout"] + check["stderr"]
        require(
            set(trace) == {"check"}
            and type(check["exit"]) is int
            and check["exit"] == 1,
            case + " refused",
        )
        if case == "N":
            require("BoundaryMismatch" in info, "explicit boundary diagnostic")
        else:
            require(
                "0 rejected, 1 with holes (1 hole)" in info,
                "unfinished proof diagnostic",
            )
        return
    require(set(trace) == {"check", "core"}, "two tool receipts")
    core = trace["core"]
    require(
        type(check["exit"]) is int
        and type(core["exit"]) is int
        and check["exit"] == core["exit"] == 0,
        case + " direct checks",
    )
    lines = core["stdout"].splitlines()
    require(
        [line for line in lines if line.startswith("kernel: ")]
        == ["kernel: new", "kernel: proved"]
        and "0 rejected, 0 with holes" in check["stderr"]
        and lines[-1] == "passed"
        and "native extensions enabled: none; items that took an answer from native code: 0"
        in lines
        and lines[-2].endswith(
            "items that took an answer from native code: 0; axioms: none"
        ),
        case + " kernel qualifications",
    )
    statement = [line for line in lines if line.startswith('"routes.balance" : ')]
    require(len(statement) == 1, "named statement")
    target = '"routes.balance" : Path "routes.Cost" ("routes.add" ("routes.add" ("routes.add" ("routes.add" "routes.one" "routes.two") "routes.two") "routes.two") "routes.eight") "routes.fifteen"'
    if case == "S":
        target = target.replace(
            '"routes.eight"', '("routes.next" "routes.eight")'
        ).replace('"routes.fifteen"', '("routes.next" "routes.fifteen")')
    require(statement == [target], "printed statement " + case)


def audit(data):
    require(
        data["version"] == "0.3.0rc1"
        and data["platform"] == ["Linux", "x86_64"]
        and re.fullmatch(r"3\.12\.\d+", data["python"]),
        "registered build platform",
    )
    require(data["upstream"] == SOURCE and data["cargo_lock_sha256"] == LOCK, "source")
    require(data["protocol_sha256"] == digest(PROTOCOL.read_bytes()), "protocol")
    require(
        data["controller_lock_sha256"]
        == digest((HERE.parents[2] / "uv.lock").read_bytes())
        and re.fullmatch("[0-9a-f]{40}", data["controller_source_commit"]),
        "controller",
    )
    require(
        data["theorem"] == "routes.balance"
        and data["commands"]
        == [
            ["antt", "check", "src"],
            ["antt-core", "--kernel", "both", "--show", "routes.balance", "cache"],
        ],
        "commands",
    )
    require(
        set(data["tools"]) == {"antt", "antt-core"}
        and len(set(data["tools"].values())) == 2
        and all(re.fullmatch("[0-9a-f]{64}", v) for v in data["tools"].values()),
        "executable identities",
    )
    files = ["claim.antt", "project.json", "reviewer.py", "emit.py", "study.py"]
    require(
        data["files"] == {p: digest((HERE / p).read_bytes()) for p in files},
        "pilot files",
    )
    intent = data["assumptions"]
    require(
        intent["path"] == [0, 2, 3, 4, 5]
        and intent["edge_costs"] == [1, 2, 2, 2]
        and intent["baseline"] == 15
        and intent["saving"] == 8
        and intent["optional_axioms"] == []
        and intent["native_extensions"] == [],
        "assumptions",
    )
    claim = (HERE / "claim.antt").read_text(encoding="utf-8")
    expected = {
        "P": claim,
        "N": claim.replace("two) eight\n", "two) (next eight)\n"),
        "H": claim.replace("balance i = fifteen", "balance i = ?unfinished"),
    }
    expected["S"] = (
        expected["N"]
        .replace("↦ fifteen ]", "↦ next fifteen ]")
        .replace("balance i = fifteen", "balance i = next fifteen")
    )
    require(
        data["target_sha256"] == digest(claim.encode())
        and data["specification_sha256"]
        == digest(claim.partition("\nbalance i = ")[0].encode()),
        "registered claim",
    )
    require(data["cases"].keys() == CASES.keys() == data["frozen"].keys(), "case set")
    for field in [
        "contract_hash",
        "run_id",
        "bundle_id",
        "evidence_id",
        "review_sha256",
    ]:
        require(len({r[field] for r in data["cases"].values()}) == 4, field)
    for case, reason in CASES.items():
        row = data["cases"][case]
        text = expected[case]
        for field in ["contract_hash", "bundle_id", "review_sha256", "inputs_sha256"]:
            require(re.fullmatch("[a-f0-9]{64}", row[field]), field + " " + case)
        require(
            row["contract_hash"] == data["frozen"][case]
            and row["evidence_id"].startswith("ev-" + row["run_id"] + "-")
            and row["proof_sha256"] == digest(text.encode())
            and row["specification_sha256"]
            == digest(text.partition("\nbalance i = ")[0].encode())
            and row["artifact_sha256"]
            == digest(json.dumps({"proof": text}, ensure_ascii=False).encode()),
            f"artifact {case}",
        )
        require(
            row["execution_status"] == "COMPLETED"
            and row["contract_status"] == "COMPLIANT"
            and row["evidence_status"] == "VERIFIED",
            f"evidence {case}",
        )
        (check,) = row["checks"]
        require(
            check["id"] == "antt"
            and check["version"] == "v1"
            and check["protocol"] == "expcon-review-v1"
            and check["timeout_seconds"] == 30
            and check["sha256"] == data["files"]["reviewer.py"]
            and check["decision"] == ("REJECT" if reason else "ACCEPT")
            and check.get("reason") == reason
            and row["review_reasons"] == ([f"antt:{reason}"] if reason else [])
            and check.get("observations")
            == row["observations"]
            == (None if reason else {"accepted_target": 1})
            and row["independent_verification"]
            == ("QUARANTINED" if reason else "AGREED")
            and row["scientific_verdict"]
            == ("INCONCLUSIVE" if reason else "SUPPORTED"),
            f"admission {case}",
        )
        direct_check(row["direct"], case)
    require(
        data["controls"]
        == {
            code: {"protocol": "expcon-review-v1", "decision": "REJECT", "reason": code}
            for code in ("TOOL_MISSING", "TOOL_PIN_MISMATCH")
        },
        "identity controls",
    )
    return {
        "transcript": "PASS",
        "cases": 4,
        "identity_controls": 2,
        "kernels_executed_by_audit": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "report", type=Path, nargs="?", default=PROTOCOL.with_name("antt-report.json")
    )
    parsed = json.loads(
        parser.parse_args().report.read_bytes(), object_pairs_hook=unique
    )
    json.dumps(parsed, allow_nan=False)
    print(json.dumps(audit(parsed), sort_keys=True))
