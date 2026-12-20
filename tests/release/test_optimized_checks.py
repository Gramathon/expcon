"""Release checks and sample data boundaries must also work under Python -O."""

import io
import json
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run_optimized(script, *args):
    return subprocess.run(
        [sys.executable, "-O", "-B", ROOT / script, *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    "source",
    [
        "tools/validation/workload/model.py",
        "src/expcon/resources/examples/cpu/model.py",
    ],
)
def test_e07_cpu_rejects_shared_id_with_optimized_python(tmp_path, source):
    dataset = tmp_path / "overlap.json"
    row = {"id": "shared", "x": [1, 2, 3, 4], "y": 0}
    dataset.write_text(json.dumps({"train": [row], "test": [row]}))
    contract = tmp_path / "parameters.json"
    contract.write_text(json.dumps({"scientific_parameters": {"epochs": 0}}))
    outputs = tmp_path / "outputs"
    args = ["--dataset", dataset, "--contract", contract, "--output-root", outputs]
    blocked = run_optimized(source, *args)
    assert blocked.returncode and "PARTITION_OVERLAP" in blocked.stderr
    assert not outputs.exists()
    dataset.write_text(json.dumps({"train": [row], "test": [{**row, "id": "unseen"}]}))
    normal = run_optimized(source, *args)
    assert normal.returncode == 0 and (outputs / "metrics.json").is_file()


def test_e02_incomplete_wheel_under_optimized_python(tmp_path):
    # Make the package names and metadata readable. Deliberately omit code.
    metadata = "Name: expcon\nVersion: 0.1.0\n\n"
    with zipfile.ZipFile(tmp_path / "expcon-0.1.0-py3-none-any.whl", "w") as wheel:
        wheel.writestr("expcon-0.1.0.dist-info/METADATA", metadata)
        wheel.writestr("expcon-0.1.0.dist-info/entry_points.txt", "")
    with tarfile.open(tmp_path / "expcon-0.1.0.tar.gz", "w:gz") as sdist:
        info = tarfile.TarInfo("expcon-0.1.0/PKG-INFO")
        info.size = len(metadata)
        sdist.addfile(info, io.BytesIO(metadata.encode()))
    result = run_optimized("tools/check_distribution.py", tmp_path)
    assert result.returncode and "wheel resources" in result.stderr
    assert '"PASS"' not in result.stdout


def test_e02_wrong_pi_package_under_optimized_python(tmp_path):
    archive = tmp_path / "unrelated.tgz"
    with tarfile.open(archive, "w:gz") as output:
        for name in (
            "package.json",
            "extensions/expcon.ts",
            "skills/expcon-research/SKILL.md",
            "README.md",
            "LICENSE",
        ):
            data = (
                b'{"name":"unrelated","version":"0.0.1"}'
                if name == "package.json"
                else b""
            )
            member = tarfile.TarInfo("package/" + name)
            member.size = len(data)
            output.addfile(member, io.BytesIO(data))
    result = run_optimized("tools/release/check_pi.py", archive)
    assert result.returncode and "Pi package identity" in result.stderr
    assert '"PASS"' not in result.stdout
