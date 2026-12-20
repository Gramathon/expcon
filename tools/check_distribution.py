"""Validate built metadata/resources without importing the working-tree package."""

import argparse
import email.parser
import json
import tarfile
import zipfile
from pathlib import Path


def require(condition, label):
    if not condition:
        raise ValueError("Validation failed for " + label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    (wheel,) = args.directory.glob("*.whl")
    (sdist,) = args.directory.glob("*.tar.gz")
    required = {
        "expcon/resources/schemas/experiment-v1.json",
        "expcon/resources/schemas/experiment-v2.json",
        "expcon/resources/schemas/campaign-v1.json",
        "expcon/campaign.py",
        "expcon/verification/engine.py",
        "expcon/verification/policy.py",
        "expcon/runner/runtime.py",
        "expcon/demo.py",
        "expcon/zlib_demo.py",
        "expcon/resources/examples/rattle_zlib/producer.py",
        "expcon/resources/examples/rattle_zlib/reviewer.py",
        "expcon/resources/examples/rattle_zlib/recording.json",
        "expcon/resources/examples/routes/producer.py",
        "expcon/resources/examples/routes/enumerate_paths.py",
        "expcon/resources/examples/routes/relax.py",
        "expcon_mcp/server.py",
        "expcon/service/controller.py",
        "expcon/backends/kaggle.py",
        "expcon/resources/kaggle_bootstrap.py",
        "expcon/resources/examples/cpu/model.py",
        "expcon/resources/examples/cpu/create_drafts.py",
        "expcon/resources/examples/cpu/generate.py",
        "expcon/resources/examples/cpu/protocol.json",
        "expcon/resources/skills/experiment-contract/SKILL.md",
        "expcon/resources/skills/experiment-contract/references/local.md",
        "expcon/resources/skills/experiment-contract/references/campaigns.md",
        "expcon/resources/templates/AGENTS.fragment.md",
    }
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        require(len(names) == len(archive.namelist()), "duplicate wheel entries")
        require(
            all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in names),
            "wheel paths",
        )
        require(required <= names, "wheel resources")
        for entry in archive.infolist():
            if entry.filename.startswith(("expcon/", "expcon_mcp/")):
                if (entry.external_attr >> 16) & 0o777 != 0o644:
                    raise ValueError("Unexpected wheel file mode: " + entry.filename)
        require(
            not any("__pycache__" in n or n.endswith(".pyc") for n in names),
            "wheel bytecode",
        )
        (metadata_name,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        metadata = email.parser.BytesParser().parsebytes(archive.read(metadata_name))
        (entries_name,) = (
            n for n in names if n.endswith(".dist-info/entry_points.txt")
        )
        require(
            "expcon = expcon.cli:main" in archive.read(entries_name).decode(),
            "CLI entry point",
        )
        require(
            "expcon-mcp = expcon_mcp.server:main"
            in archive.read(entries_name).decode(),
            "MCP entry point",
        )
    with tarfile.open(sdist) as archive:
        members = archive.getnames()
        require(
            not any("__pycache__" in n or n.endswith(".pyc") for n in members),
            "source bytecode",
        )
        prefix = members[0].split("/")[0]
        require(len(set(members)) == len(members), "duplicate source members")
        require(
            all(item.isfile() or item.isdir() for item in archive.getmembers()),
            "source member types",
        )
        require(
            {
                prefix + "/" + f
                for f in (
                    "README.md",
                    "docs/images/research.svg",
                    "docs/images/research-compact.svg",
                    "docs/images/shortcut.svg",
                    "docs/images/detour.svg",
                    "docs/images/demo.png",
                    "docs/images/demo-compact.png",
                    "docs/images/review.svg",
                    "docs/images/review-compact.svg",
                    "CITATION.cff",
                    "uv.lock",
                    "TRUST_MODEL.md",
                    "MIGRATION_GUIDE.md",
                    "RELEASE_NOTES.md",
                )
            }
            <= set(members),
            "source documents",
        )
        require(
            {f"{prefix}/src/{name}" for name in required} <= set(members),
            "source package resources",
        )
        member = archive.extractfile(f"{prefix}/PKG-INFO")
        require(member is not None, "source metadata")
        source_metadata = email.parser.BytesParser().parsebytes(member.read())
    for key in ["Name", "Version", "Requires-Python"]:
        require(
            metadata[key] and metadata[key] == source_metadata[key],
            "matching package metadata",
        )
    require(metadata["Name"] == "expcon", "distribution name")
    require(
        wheel.name == f"expcon-{metadata['Version']}-py3-none-any.whl", "wheel name"
    )
    require(sdist.name == f"expcon-{metadata['Version']}.tar.gz", "source archive name")
    require(metadata["Requires-Python"] == ">=3.10", "Python version constraint")
    require(metadata["License-Expression"] == "MIT", "license expression")
    require(
        metadata["Description-Content-Type"] == "text/markdown", "description format"
    )
    dependencies = metadata.get_all("Requires-Dist", [])
    require(
        any("tomli" in item and "3.11" in item for item in dependencies),
        "Python 3.10 TOML dependency",
    )
    for extra in ("mcp", "kaggle", "tinker"):
        require(
            extra in metadata.get_all("Provides-Extra", []), "declared package extra"
        )
    for name in ("kaggle", "tinker", "mcp", "uvicorn"):
        require(
            all("extra ==" in d for d in dependencies if d.startswith(name)),
            "optional runtime dependency",
        )
    print(
        json.dumps(
            {
                "status": "PASS",
                "wheel": wheel.name,
                "sdist": sdist.name,
                "resources_checked": sorted(required),
                "dependencies": dependencies,
            }
        )
    )


if __name__ == "__main__":
    main()
