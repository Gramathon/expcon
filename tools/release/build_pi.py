"""Build two Pi packages from clean copies of the committed standalone adapter."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from check_pi import check
from version import ROOT, versions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use a new or empty Pi build output directory")
    output.mkdir(parents=True, exist_ok=True)
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    version = versions()[1]
    hashes = []
    with tempfile.TemporaryDirectory(prefix="expcon-pi-build-") as temporary:
        for name in ("first", "second"):
            source = Path(temporary) / name
            source.mkdir()
            for filename in (
                "package.json",
                "extensions/expcon.ts",
                "skills/expcon-research/SKILL.md",
                "README.md",
                "LICENSE",
            ):
                path = source / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(
                    subprocess.check_output(
                        [
                            "git",
                            "show",
                            f"{revision}:integrations/pi-expcon/{filename}",
                        ],
                        cwd=ROOT,
                    )
                )
                # npm stores the mode read from disk, including the caller's umask.
                path.chmod(0o644)
            subprocess.run(
                ["npm", "pack", "--ignore-scripts", "--json"],
                cwd=source,
                umask=0o022,
                check=True,
                capture_output=True,
            )
            package = source / f"pi-expcon-{version}.tgz"
            check(package)
            hashes.append(hashlib.sha256(package.read_bytes()).hexdigest())
        if hashes[0] != hashes[1]:
            raise ValueError("Pi packages differ across clean builds")
        with package.open("rb") as src, (output / package.name).open("xb") as dest:
            shutil.copyfileobj(src, dest)
    report = {
        "status": "PASS",
        "source_commit": revision,
        "builds": hashes,
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "npm": subprocess.check_output(["npm", "--version"], text=True).strip(),
    }
    with (output / "build-report.json").open("x") as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
