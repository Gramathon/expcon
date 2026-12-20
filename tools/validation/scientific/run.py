"""Run an installed EXPCON wheel off-tree and send the evidence to a stdlib-only checker."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=ROOT).strip()


def controller(job, dist, revision):
    if dist is None:
        dist = job / "dist"
        subprocess.run(
            [sys.executable, "-B", ROOT / "tools/release/build.py", dist],
            cwd=ROOT,
            check=True,
        )
    (wheel,) = dist.glob("*.whl")
    sha = hashlib.sha256(wheel.read_bytes()).hexdigest()
    report = json.loads((dist / "build-report.json").read_bytes())
    if (
        report["source_commit"] != revision
        or report["status"] != "PASS"
        or [build[wheel.name] for build in report["builds"]] != [sha, sha]
    ):
        raise ValueError("Wheel does not match both builds for this revision")
    python = job / "controller/bin/python"
    deps = job / "requirements.txt"
    subprocess.run(
        [
            "uv",
            "export",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--no-header",
            "--output-file",
            deps,
        ],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    for args in [
        ["venv", job / "controller", "--python", sys.executable],
        [
            "pip",
            "install",
            "--python",
            python,
            "--compile-bytecode",
            "--require-hashes",
            "-r",
            deps,
        ],
        [
            "pip",
            "install",
            "--python",
            python,
            "--compile-bytecode",
            "--no-deps",
            wheel,
        ],
        ["pip", "check", "--python", python],
    ]:
        subprocess.run(["uv", *args], check=True, cwd=job)
    return python, wheel


def retain(job, bundle):
    # Only the new, credential-free synthetic workspaces belong in the CI artifact.
    for name in ("workspace", "corrupt"):
        original = job / name
        if not original.exists():
            continue
        dest = bundle / name
        dest.mkdir()
        for relative in (
            ".expcon",
            "experiments",
            "scripts",
            "uv.lock",
            "pyproject.toml",
            "plan.json",
        ):
            source = original / relative
            if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
                raise ValueError("Unexpected link in study evidence")
            if source.is_dir():
                shutil.copytree(source, dest / relative)
            elif source.is_file():
                shutil.copyfile(source, dest / relative)


def run(job, profile, dist):
    if job.is_relative_to(ROOT):
        raise ValueError("Choose a new directory outside the checkout")
    job.mkdir(parents=True)
    bundle = job / "evidence"
    bundle.mkdir()
    revision = git("rev-parse", "HEAD")
    if git("status", "--porcelain"):
        raise ValueError("Run from a clean checkout")
    python, wheel = controller(job, dist, revision)
    shutil.copytree(
        HERE / "v1", bundle / "v1", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copyfile(HERE / "REPRODUCE.md", bundle / "REPRODUCE.md")
    clean = {
        "PATH": str(python.parent) + os.pathsep + os.defpath,
        "HOME": str(job),
        "LC_ALL": "C.UTF-8",
        "PYTHONPYCACHEPREFIX": str(job / "bytecode"),
    }
    try:
        subprocess.run(
            [python, "-I", "-B", HERE / "conduct.py", wheel, profile, revision],
            env=clean,
            cwd=job,
            check=True,
        )
    finally:
        retain(job, bundle)
    # A fresh interpreter has neither site packages nor the checkout on sys.path.
    replay = [
        sys.executable,
        "-I",
        "-S",
        "-B",
        HERE / "replay.py",
        bundle,
        "--profile",
        profile,
        "--commit",
        revision,
        "--wheel",
        wheel,
    ]
    subprocess.run(
        [*replay, "--record"], cwd=job, env=clean, check=True, stdout=subprocess.DEVNULL
    )
    subprocess.run(replay, cwd=job, env=clean, check=True)
    if git("rev-parse", "HEAD") != revision:
        raise ValueError("Source revision changed during validation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--dist",
        type=Path,
        help="Directory containing the release wheel and build-report.json",
    )
    parser.add_argument(
        "--profile", choices=("smoke", "full", "extended", "release"), required=True
    )
    args = parser.parse_args()
    job = args.output.resolve()
    if job.exists():
        parser.error("Use a new output directory. Earlier evidence is retained.")
    run(job, args.profile, args.dist.resolve() if args.dist else None)


if __name__ == "__main__":
    main()
