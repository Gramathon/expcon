"""Exercise exact distributions outside the checkout without development packages."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_runtime(label, interpreter, wheel, sdist, report):
    scratch = Path(tempfile.mkdtemp(prefix="expcon-clean-")).resolve()
    target = scratch / "controller"
    python = target / "bin/python"
    cli = target / "bin/expcon"
    skills = scratch / "skills"
    skills.mkdir()
    environment = {
        k: v
        for k, v in os.environ.items()
        if k
        in {
            "PATH",
            "LANG",
            "LC_ALL",
            "UV_CACHE_DIR",
            "UV_PYTHON_INSTALL_DIR",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "UV_NO_PROGRESS",
        }
    }
    environment.update(HOME=str(scratch), PYTHONDONTWRITEBYTECODE="1")
    row = {"python": label, "environment": str(target), "status": "FAIL", "events": []}
    report["checks"].append(row)

    def execute(*parts, cwd=scratch):
        command = list(map(str, parts))
        result = subprocess.run(
            command,
            cwd=cwd,
            env=environment,
            text=True,
            capture_output=True,
            timeout=240,
        )
        row["events"].append(
            {
                "command": command,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        )
        if result.returncode:
            raise RuntimeError("Clean installation check failed. See retained report.")
        return result.stdout

    execute("uv", "venv", target, "--python", interpreter)
    execute("uv", "pip", "install", "--python", python, wheel)
    execute("uv", "pip", "check", "--python", python)
    probe = """
import expcon, importlib.util, json, sys
from pathlib import Path
from importlib.resources import files

if any(importlib.util.find_spec(name) for name in ("pytest", "mcp")):
    raise ValueError("Expected the core package without extras")
if not Path(expcon.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
    raise ValueError("Package imported from outside the test environment")
for schema in ("experiment-v2.json", "campaign-v1.json"):
    if not files("expcon").joinpath("resources/schemas", schema).is_file():
        raise ValueError("Missing installed schema " + schema)
print(json.dumps({"version": expcon.__version__, "python": sys.version.split()[0]}))
"""
    runtime = json.loads(execute(python, "-I", "-B", "-c", probe))
    if (
        not runtime["python"].startswith(label + ".")
        or wheel.name != f"expcon-{runtime['version']}-py3-none-any.whl"
    ):
        raise ValueError("Interpreter or installed module version mismatch")
    row["runtime"] = runtime
    execute(cli, "--version")
    execute(cli, "--help")
    doctor = json.loads(execute(cli, "doctor", "--json"))
    if doctor["status"] != "READY":
        raise ValueError("Installed package failed its health check")
    execute(cli, "skill", "install", "--target", skills, "--json")
    status = json.loads(execute(cli, "skill", "status", "--target", skills, "--json"))
    if (
        not status["installed"]["compatible"]
        or not (skills / "experiment-contract/references/campaigns.md").is_file()
    ):
        raise ValueError("Installed skill incomplete")
    row["skill_version"] = status["installed"]["skill_version"]
    demo = scratch / "routes"
    start = time.monotonic()
    result = json.loads(execute(cli, "demo", "--workspace", demo, "--json"))
    elapsed = time.monotonic() - start
    decisions = [
        [r["independent_verification"], r["scientific_verdict"]] for r in result["runs"]
    ]
    if (
        decisions != [["QUARANTINED", "INCONCLUSIVE"], ["AGREED", "SUPPORTED"]]
        or elapsed > 300
    ):
        raise ValueError("Demo acceptance failed")
    first, second = result["runs"]
    if first["estimated_saving"] != 13 or second["review"]["observations"] != {
        "saving": 8,
        "optimal": 1,
    }:
        raise ValueError("Unexpected demo measurements")
    for item in result["runs"]:
        current = json.loads(execute(cli, "result", item["run_id"], "--json", cwd=demo))
        if (
            not current["adjudication_current"]
            or current["adjudication"]["scientific_verdict"]
            != item["scientific_verdict"]
        ):
            raise ValueError("Restart lost the selected decision")
    replay = json.loads(
        execute(
            python,
            "-I",
            "-B",
            Path(__file__).with_name("reproduce_demo.py").resolve(),
            demo,
        )
    )
    row["demo"] = {
        "decisions": decisions,
        "seconds": elapsed,
        "independent_replay": replay["status"],
    }
    zlib_demo = scratch / "zlib"
    start = time.monotonic()
    result = json.loads(
        execute(cli, "demo", "rattle-zlib", "--workspace", zlib_demo, "--json")
    )
    elapsed = time.monotonic() - start
    replay = json.loads(
        execute(
            python,
            "-I",
            "-S",
            "-B",
            Path(__file__).with_name("reproduce_zlib.py").resolve(),
            zlib_demo,
        )
    )
    verdicts = [item["scientific_verdict"] for item in result["runs"]]
    if (
        elapsed > 300
        or result["mode"] != "recorded"
        or replay["status"] != "PASS"
        or replay["mode"] != result["mode"]
        or replay["protocol"] != result["protocol"]
        or verdicts != [r["verdict"] for r in replay["results"]]
    ):
        raise ValueError("Zlib demo or its independent replay failed")
    row["zlib_demo"] = {
        "seconds": elapsed,
        "mode": result["mode"],
        "verdicts": verdicts,
        "protocol": result["protocol"],
        "independent_replay": replay["status"],
    }
    row["runtime_controls"] = json.loads(
        execute(
            python,
            "-I",
            "-B",
            Path(__file__).with_name("runtime_smoke.py").resolve(),
            scratch / "runtime",
        )
    )
    if sdist:
        other = scratch / "from-source"
        execute("uv", "venv", other, "--python", interpreter)
        execute(
            "uv",
            "pip",
            "install",
            "--no-cache",
            "--python",
            other / "bin/python",
            sdist,
        )
        installed = json.loads(execute(other / "bin/python", "-I", "-B", "-c", probe))
        if installed != runtime:
            raise ValueError("Source installation mismatch")
        execute(other / "bin/expcon", "doctor", "--json")
        row["sdist_installed"] = True
    execute("uv", "pip", "install", "--python", python, str(wheel) + "[mcp]")
    execute("uv", "pip", "check", "--python", python)
    execute(target / "bin/expcon-mcp", "--help")
    row["mcp"] = json.loads(
        execute(python, "-I", "-B", Path(__file__).with_name("mcp_smoke.py").resolve())
    )
    row["status"] = "PASS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--sdist", type=Path)
    parser.add_argument(
        "--interpreter", action="append", required=True, metavar="LABEL=PATH"
    )
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise ValueError("Refusing to replace a packaging report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    wheel = args.wheel.resolve()
    sdist = args.sdist.resolve() if args.sdist else None
    report = {
        "wheel": wheel.name,
        "wheel_sha256": digest(wheel),
        "sdist_sha256": digest(sdist) if sdist else None,
        "checks": [],
    }
    try:
        for declaration in args.interpreter:
            label, interpreter = declaration.split("=", 1)
            check_runtime(label, interpreter, wheel, sdist, report)
    finally:
        with args.report.open("x") as out:
            json.dump(report, out, indent=2, sort_keys=True)
            out.write("\n")
    print(json.dumps({row["python"]: row["status"] for row in report["checks"]}))


if __name__ == "__main__":
    main()
