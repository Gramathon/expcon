"""E14 only. Provision with a trusted case map, never with producer-supplied tools."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

PROTOCOL = "expcon-review-v1"
THEOREM = "routes.balance"
STATEMENT = (
    '"routes.balance" : Path "routes.Cost" '
    '("routes.add" ("routes.add" ("routes.add" ("routes.add" "routes.one" "routes.two") '
    '"routes.two") "routes.two") "routes.eight") "routes.fifteen"'
)
PROJECT = '{"name":"routes"}\n'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reject(reason: str) -> dict:
    return {"protocol": PROTOCOL, "decision": "REJECT", "reason": reason}


def decision(request: dict) -> dict:
    policy = request["fixtures"]["target"]["cases"]["pinned"]
    artifact = request["artifacts"]["candidate.json"]
    if request["protocol"] != PROTOCOL or set(artifact) != {"proof"}:
        return reject("BAD_ARTIFACT")
    proof = artifact["proof"].encode("utf-8")
    if len(proof) > 4096 or proof != request["parameters"]["proof"].encode("utf-8"):
        return reject("ARTIFACT_CHANGED")
    if (
        policy["project_sha256"] != sha(PROJECT.encode())
        or policy["theorem"] != THEOREM
        or sha(proof) not in policy["permitted_inputs"]
    ):
        return reject("UNREGISTERED_CHECK")
    # Copy the checked bytes, including tools, to a private temporary directory.
    # No PATH lookup, shared cache, mounts, dynamic checker selection or axiom flags.
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for name in ("antt", "antt-core"):
            identity = policy["tools"][name]
            binary = Path(identity["path"])
            if not binary.is_absolute() or binary.is_symlink() or not binary.is_file():
                return reject("TOOL_MISSING")
            data = binary.read_bytes()
            if sha(data) != identity["sha256"]:
                return reject("TOOL_PIN_MISMATCH")
            (root / name).write_bytes(data)
            (root / name).chmod(0o500)
        (root / "src").mkdir()
        (root / "cache").mkdir()
        (root / "src/Lib.antt").write_bytes(proof)
        (root / "antt-project.json").write_bytes(PROJECT.encode())

        def run(name: str, *args: str):
            return subprocess.run(
                [root / name, *args],
                capture_output=True,
                env={"ANTT_CACHE_DIR": str(root / "cache"), "HOME": str(root)},
                cwd=root,
                timeout=10,
            )

        checked = run("antt", "check", "src")
        if checked.returncode == 1:
            return reject("FRONT_END_REFUSED")
        if checked.returncode != 0:
            return reject("FRONT_END_FAILURE")
        core = run("antt-core", "--kernel", "both", "--show", THEOREM, "cache")
        output = core.stdout.decode("utf-8")
        lines = output.splitlines()
        if (
            core.returncode
            or [x for x in lines if x.startswith("kernel: ")]
            != ["kernel: new", "kernel: proved"]
            or [
                line for line in lines if line.startswith("native extensions enabled: ")
            ]
            != [
                "native extensions enabled: none; items that took an answer from native code: 0"
            ]
            or sum(line.startswith(f'"{THEOREM}" : ') for line in lines) != 1
            or not lines[-2].endswith(
                "items that took an answer from native code: 0; axioms: none"
            )
            or lines[-1:] != ["passed"]
        ):
            return reject("NAMED_RECHECK_FAILED")
        # A valid theorem with the right name can still be a different claim.
        if (
            STATEMENT not in lines
            or sha(proof) != policy["proof_sha256"]
            or sha(proof.split(b"\nbalance i = ")[0]) != policy["specification_sha256"]
        ):
            return reject("TARGET_MISMATCH")
        return {
            "protocol": PROTOCOL,
            "decision": "ACCEPT",
            "observations": {"accepted_target": 1},
        }


if __name__ == "__main__":
    print(json.dumps(decision(json.load(sys.stdin))))
