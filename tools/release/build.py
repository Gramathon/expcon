"""Build twice from the same committed tree, normalizing only tar metadata."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from version import check

ROOT = Path(__file__).resolve().parents[2]
EPOCH = 1767225600  # 2026-01-01 UTC, independent of clocks and checkout mtimes.


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(source, target, prefix):
    """Keep file bytes intact. Exclude local ownership, order, times and PAX metadata."""
    with tarfile.open(source, "r:gz") as original, target.open("xb") as raw:
        members = sorted(original.getmembers(), key=lambda item: item.name)
        seen = set()
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=EPOCH) as output:
            with tarfile.open(
                fileobj=output, mode="w", format=tarfile.PAX_FORMAT
            ) as archive:
                for item in members:
                    path = PurePosixPath(item.name)
                    if (
                        not path.parts
                        or path.parts[0] != prefix
                        or ".." in path.parts
                        or path in seen
                        or str(path) != item.name
                        or "\\" in item.name
                        or not (item.isfile() or item.isdir())
                    ):
                        raise ValueError("Unexpected source member: " + item.name)
                    seen.add(path)
                    record = tarfile.TarInfo(item.name)
                    record.type = tarfile.DIRTYPE if item.isdir() else tarfile.REGTYPE
                    record.size = item.size if item.isfile() else 0
                    record.mode = 0o755 if item.isdir() or item.mode & 0o111 else 0o644
                    record.mtime = EPOCH
                    archive.addfile(
                        record, original.extractfile(item) if item.isfile() else None
                    )
        if PurePosixPath(prefix + "/PKG-INFO") not in seen:
            raise ValueError("Missing source metadata")


def build(work, revision, version):
    source = work / "checkout"
    output = work / "normalized"
    source.mkdir(parents=True)
    output.mkdir()
    # Only committed package inputs enter the build, even from a development worktree.
    archive = work / "tree.tar"
    subprocess.run(
        [
            "git",
            "archive",
            "--output",
            str(archive),
            revision,
            "--",
            "src",
            "pyproject.toml",
            "uv.lock",
            "MANIFEST.in",
            "README.md",
            "docs/images",
            "LICENSE",
            "CITATION.cff",
            "RELEASE_NOTES.md",
            "MIGRATION_GUIDE.md",
            "TRUST_MODEL.md",
        ],
        cwd=ROOT,
        check=True,
    )
    with tarfile.open(archive) as tree:
        for member in tree:
            if not member.isfile() and not member.isdir():
                raise ValueError("Unexpected repository member")
            target = source / member.name
            target.resolve().relative_to(source.resolve())
            if member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with tree.extractfile(member) as inp, target.open("xb") as out:
                    shutil.copyfileobj(inp, out)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    env = dict(
        os.environ,
        SOURCE_DATE_EPOCH=str(EPOCH),
        PYTHONHASHSEED="0",
        TZ="UTC",
        PYTHONDONTWRITEBYTECODE="1",
    )
    for key in ("PYTHONPATH", "UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV"):
        env.pop(key, None)
    command = ["uv", "build", "--no-sources", "--python", sys.executable]
    # The build backend derives wheel member modes from staged files. Restrict
    # this default to the child inside the private temporary build directory.
    subprocess.run(
        [*command, "--sdist", "--out-dir", str(work / "raw")],
        cwd=source,
        env=env,
        umask=0o022,
        check=True,
    )
    (original,) = (work / "raw").glob("*.tar.gz")
    sdist = output / original.name
    normalize(original, sdist, f"expcon-{version}")
    subprocess.run(
        [*command, str(sdist), "--wheel", "--out-dir", str(output)],
        cwd=work,
        env=env,
        umask=0o022,
        check=True,
    )
    (wheel,) = output.glob("*.whl")
    if (
        wheel.name != f"expcon-{version}-py3-none-any.whl"
        or sdist.name != f"expcon-{version}.tar.gz"
    ):
        raise ValueError("Built version differs from release metadata")
    subprocess.run(
        [sys.executable, "-I", str(ROOT / "tools/check_distribution.py"), str(output)],
        check=True,
    )
    return [sdist, wheel]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    directory = parser.parse_args().output.resolve()
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("Use a new or empty build output directory")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT
    ):
        raise ValueError("Commit the intended source revision before building")
    version = check()["python"]
    with tempfile.TemporaryDirectory(prefix="expcon-repeat-build-") as tmp:
        pairs = [
            build(Path(tmp) / name, revision, version) for name in ("first", "second")
        ]
        hashes = [{p.name: digest(p) for p in pair} for pair in pairs]
        if hashes[0] != hashes[1]:
            raise ValueError(f"Repeat build mismatch: {hashes}")
        directory.mkdir(parents=True, exist_ok=True)
        for file in pairs[0]:
            with file.open("rb") as src, (directory / file.name).open("xb") as out:
                shutil.copyfileobj(src, out)
        report = {
            "status": "PASS",
            "source_commit": revision,
            "python": sys.version.split()[0],
            "uv": subprocess.check_output(["uv", "--version"], text=True).strip(),
            "source_date_epoch": EPOCH,
            "builds": hashes,
        }
        with (directory / "build-report.json").open("x") as out:
            json.dump(report, out, indent=2, sort_keys=True)
            out.write("\n")
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
