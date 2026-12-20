"""One explicit quality policy shared by local validation and CI."""

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

# Legacy formatting is tracked separately; no implicit whole-repository reformat.
FORMAT_PATHS = [
    "src/expcon/adjudication/acceptance.py",
    "src/expcon/evidence/collection.py",
    "src/expcon/evidence/selection.py",
    "src/expcon/evidence/archive.py",
    "src/expcon/evidence/comparison.py",
    "src/expcon/service/protocol.py",
    "src/expcon/verification",
    "src/expcon/cli/research.py",
    "src/expcon/campaign.py",
    "src/expcon/demo.py",
    "src/expcon/zlib_demo.py",
    "src/expcon/resources/examples/rattle_zlib",
    "src/expcon/resources/examples/routes",
    "tests/research",
    "tests/release",
    "src/expcon/runner/inputs.py",
    "src/expcon/runner/runtime.py",
    "src/expcon/runner/observation.py",
    "tests/integrity/test_release_regressions.py",
    "tools",
]


def check_guides():
    # Ignore historical recovery records and private ignored workspaces.
    guides = [
        *Path(".").glob("*.md"),
        *Path("docs").glob("*.md"),
        *Path("docs").glob("*/*.md"),
        Path("schemas/README.md"),
    ]
    for guide in guides:
        if "recovery" in guide.parts:
            continue
        for target in re.findall(r"\]\(([^)]+)\)", guide.read_text(encoding="utf-8")):
            if not target.startswith(("https:", "http:", "mailto:", "#")):
                if not (guide.parent / target.split("#", 1)[0]).exists():
                    raise ValueError(f"Broken link in {guide}: {target}")
    version = json.loads(
        subprocess.check_output([sys.executable, "-B", "tools/release/version.py"])
    )
    citation = yaml.safe_load(Path("CITATION.cff").read_text())
    status = json.loads(Path("docs/IMPLEMENTATION_STATUS.json").read_bytes())
    skill = Path("src/expcon/resources/skills/experiment-contract/SKILL.md")
    metadata = yaml.safe_load(skill.read_text().split("---", 2)[1])["metadata"]
    if (
        citation["version"] != version["python"]
        or status["python_version"] != version["python"]
        or status["candidate"] != version["tag"]
        or metadata["skill_version"] != version["python"]
        or metadata["tool_schema"] != status["tool_schema"]
    ):
        raise ValueError("Candidate, citation, skill or protocol version drift")


def main():
    check_guides()
    for command in [
        [
            "ruff",
            "check",
            "--no-cache",
            "src/",
            "tools/",
            "tests/integrity/test_release_regressions.py",
            "tests/research",
            "tests/release",
        ],
        ["ruff", "format", "--check", "--no-cache", *FORMAT_PATHS],
        ["mypy", "--cache-dir=/tmp/expcon-release-mypy", "src/"],
    ]:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
