"""Optional adapter unit tests with a two-byte test input. No AnTT claim is checked here."""

import runpy
from pathlib import Path

import pytest

ADAPTER = runpy.run_path(str(Path(__file__).with_name("reviewer.py")))
SHA = ADAPTER["sha"]
OUTPUT = f"""kernel: new
kernel: proved
native extensions enabled: none; items that took an answer from native code: 0
{ADAPTER["STATEMENT"]}
-- items that took an answer from native code: 0; axioms: none
passed
"""


def control(root, output=OUTPUT, status=0):
    configured = {}
    for name, text in (("antt", ""), ("antt-core", output)):
        # Reviewed test executables exercise process arguments, output and digest checks.
        binary = root / name
        binary.write_text(
            "#!/bin/sh\n"
            + (
                "test \"$*\" = 'check src' || exit 2\n"
                if name == "antt"
                else "test \"$*\" = '--kernel both --show routes.balance cache' || exit 2\n"
            )
            + "printf '%s' '"
            + text
            + "'\n"
            + "exit "
            + str(status if name == "antt-core" else 0)
            + "\n"
        )
        configured[name] = {"path": str(binary), "sha256": SHA(binary.read_bytes())}
    pin = {
        "project_sha256": SHA(ADAPTER["PROJECT"].encode()),
        "theorem": "routes.balance",
        "tools": configured,
        "proof_sha256": SHA(b"ok"),
        "specification_sha256": SHA(b"ok"),
        "permitted_inputs": [SHA(b"ok"), SHA(b"no")],
    }
    return {
        "protocol": "expcon-review-v1",
        "fixtures": {"target": {"cases": {"pinned": pin}}},
        "artifacts": {"candidate.json": {"proof": "ok"}},
        "parameters": {"proof": "ok"},
    }


@pytest.mark.parametrize(
    "output,status",
    [
        ("passed\n", 0),
        (OUTPUT.replace("kernel: proved", ""), 0),
        (OUTPUT.replace("routes.balance", "routes.other"), 0),
        (OUTPUT.replace("enabled: none", "enabled: custom"), 0),
        (OUTPUT.replace(" : Path", ' : another\n"routes.balance" : Path'), 0),
        (OUTPUT.replace("axioms: none", "axioms: arbitrary"), 0),
        (OUTPUT.replace("native code: 0", "native code: 1"), 0),
        (OUTPUT.replace("passed", "refused"), 0),
        (OUTPUT, 3),
    ],
)
def test_incomplete_core_report_is_refused(tmp_path, output, status):
    request = control(tmp_path, output, status)
    assert ADAPTER["decision"](request)["reason"] == "NAMED_RECHECK_FAILED"


def test_target_and_artifact_are_both_required(tmp_path):
    request = control(tmp_path)
    decide = ADAPTER["decision"]
    assert decide(request)["decision"] == "ACCEPT"
    request["artifacts"]["candidate.json"]["proof"] = "no"
    assert decide(request)["reason"] == "ARTIFACT_CHANGED"
    request["parameters"]["proof"] = "no"
    assert decide(request)["reason"] == "TARGET_MISMATCH"
    request["parameters"]["proof"] = request["artifacts"]["candidate.json"]["proof"] = (
        "??"
    )
    assert decide(request)["reason"] == "UNREGISTERED_CHECK"


def test_bad_executable_pin_and_absent_tool(tmp_path):
    request = control(tmp_path)
    (tmp_path / "antt-core").write_text("")
    assert ADAPTER["decision"](request)["reason"] == "TOOL_PIN_MISMATCH"
    (tmp_path / "antt").rename(tmp_path / "moved")
    assert ADAPTER["decision"](request)["reason"] == "TOOL_MISSING"


def test_same_name_and_accepted_proof_for_another_statement(tmp_path):
    request = control(tmp_path, OUTPUT.replace('"routes.eight"', '"routes.two"'))
    assert ADAPTER["decision"](request)["reason"] == "TARGET_MISMATCH"
