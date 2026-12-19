"""Validate built metadata/resources without importing the working-tree package."""

import argparse
import email.parser
import json
import tarfile
import zipfile
from pathlib import Path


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
        assert len(names) == len(archive.namelist())
        assert all(
            not Path(n).is_absolute() and ".." not in Path(n).parts for n in names
        )
        assert required <= names, required - names
        for entry in archive.infolist():
            if entry.filename.startswith(("expcon/", "expcon_mcp/")):
                if (entry.external_attr >> 16) & 0o777 != 0o644:
                    raise ValueError("Unexpected wheel file mode: " + entry.filename)
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
        (metadata_name,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        metadata = email.parser.BytesParser().parsebytes(archive.read(metadata_name))
        (entries_name,) = (
            n for n in names if n.endswith(".dist-info/entry_points.txt")
        )
        assert "expcon = expcon.cli:main" in archive.read(entries_name).decode()
        assert (
            "expcon-mcp = expcon_mcp.server:main" in archive.read(entries_name).decode()
        )
    with tarfile.open(sdist) as archive:
        members = archive.getnames()
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in members)
        prefix = members[0].split("/")[0]
        assert len(set(members)) == len(members)
        assert all(item.isfile() or item.isdir() for item in archive.getmembers())
        assert {
            prefix + "/" + f
            for f in (
                "CITATION.cff",
                "uv.lock",
                "TRUST_MODEL.md",
                "MIGRATION_GUIDE.md",
                "RELEASE_NOTES.md",
            )
        } <= set(members)
        assert {f"{prefix}/src/{name}" for name in required} <= set(members)
        member = archive.extractfile(f"{prefix}/PKG-INFO")
        assert member is not None
        source_metadata = email.parser.BytesParser().parsebytes(member.read())
    for key in ["Name", "Version", "Requires-Python"]:
        assert metadata[key] and metadata[key] == source_metadata[key]
    assert metadata["Name"] == "expcon"
    assert wheel.name == f"expcon-{metadata['Version']}-py3-none-any.whl"
    assert sdist.name == f"expcon-{metadata['Version']}.tar.gz"
    assert metadata["Requires-Python"] == ">=3.10"
    assert metadata["License-Expression"] == "MIT"
    assert metadata["Description-Content-Type"] == "text/markdown"
    dependencies = metadata.get_all("Requires-Dist", [])
    assert any("tomli" in item and "3.11" in item for item in dependencies)
    for extra in ("mcp", "kaggle", "tinker"):
        assert extra in metadata.get_all("Provides-Extra", [])
    for name in ("kaggle", "tinker", "mcp", "uvicorn"):
        assert all("extra ==" in d for d in dependencies if d.startswith(name))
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
