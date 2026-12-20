"""Black-box fault injection against disposable copies of a real scientific run."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPLAY = Path(__file__).resolve().parents[2] / "tools/validation/scientific/replay.py"


def read(path):
    return json.loads(path.read_bytes())


def change_verdict(copy, name):
    # Replace a decision and its selected receipt digest together. The checker must
    # detect the wrong *meaning*, even though this copy's receipt hash now matches.
    row = read(copy / "results.json")["arms"][name]
    base = copy / ("corrupt" if name == "corrupt" else "workspace")
    run = base / ".expcon/runs" / row["run_id"]
    (report,) = (run / "adjudications").glob("*.json")
    decision = read(report)
    decision["scientific_verdict"] = (
        "NOT_SUPPORTED" if row["scientific_verdict"] == "SUPPORTED" else "SUPPORTED"
    )
    report.write_text(json.dumps(decision))
    record = read(run / "run.json")
    record["metadata"]["adjudication_sha256"] = hashlib.sha256(
        report.read_bytes()
    ).hexdigest()
    (run / "run.json").write_text(json.dumps(record))
    latest = sorted((run / "journal").glob("*.json"))[-1]
    latest.write_text(json.dumps({**read(latest), "record": record}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    command = [
        sys.executable,
        "-I",
        "-S",
        "-O",
        "-B",
        REPLAY,
        "--commit",
        args.commit,
        "--profile",
        args.profile,
    ]

    def accepted():
        return subprocess.check_output([*command, args.evidence], timeout=120)

    original = accepted()
    arms = read(args.evidence / "results.json")["arms"]
    for name in arms:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "evidence"
            shutil.copytree(args.evidence, copy)
            change_verdict(copy, name)
            result = subprocess.run(
                [*command, copy], capture_output=True, text=True, timeout=120
            )
            if not result.returncode or not result.stderr.rstrip().endswith(
                f"Scientific validation failed: {name} adjudication vs independent oracle"
            ):
                raise RuntimeError(
                    f"Wrong disposition was not caught by the oracle for {name}"
                )
    if accepted() != original:
        raise RuntimeError("Original scientific evidence changed")
    print(
        f"The independent checker rejected {len(arms)} altered decisions on disposable copies. "
        "The original evidence still passed replay."
    )


if __name__ == "__main__":
    main()
