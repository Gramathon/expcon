"""Optional installed-client checks. No inference, user config or credentials."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

CATALOG = (
    Path(__file__).resolve().parents[2] / "docs/agent-integrations/expcon-tools-v2.json"
)


def checked_decisions(call, demo, cwd, catalog, version):
    """Read two real, retained decisions through the client's structured MCP route."""
    doctor = call("expcon_doctor")
    if (
        doctor["version"] != version
        or doctor["workspace"] != str(cwd)
        or doctor["protocol"] != catalog["capabilities"]
    ):
        raise ValueError("Codex reached a different workspace or controller")
    decisions = []
    for entry in demo["runs"]:
        ref = entry["experiment"]
        draft = call("experiment_inspect", experiment=ref)
        if not draft["frozen"] or draft["contract"]["schema_version"] != 2:
            raise ValueError("Expected the two reviewed demo contracts")

        def validate():
            checked = call("experiment_validate", experiment=ref)
            if (
                checked["status"] != "VALID"
                or checked["contract_hash"] != entry["contract_hash"]
            ):
                raise ValueError("Invalid or changed demo contract")

        validate()
        prior = call("research_prior", experiment=ref)
        (match,) = [
            item for item in prior["items"] if item["relation"] == "SAME_DESIGN"
        ]
        validate()
        result = call("experiment_result", run_id=match["run_id"])
        if (
            match["run_id"] != entry["run_id"]
            or result["run_id"] != entry["run_id"]
            or result["contract_hash"] != entry["contract_hash"]
            or result["bundle_id"] != entry["bundle_id"]
            or result["adjudication_current"] is not True
            or result["selection_issues"]
        ):
            raise ValueError("Codex could not recover the current demo result")
        row = result["adjudication"]
        keys = ("independent_verification", "scientific_verdict")
        if row["evidence_status"] != "VERIFIED" or any(
            row[k] != match[k] or row[k] != entry[k] for k in keys
        ):
            raise ValueError("Retained and retrieved decisions disagree")
        decisions.append([row[k] for k in keys])
    if decisions != [["QUARANTINED", "INCONCLUSIVE"], ["AGREED", "SUPPORTED"]]:
        raise ValueError("Expected quarantined shortcut and supported detour")
    return decisions


def codex_discover(command, cwd, env, catalog, demo, version):
    """Connect an ephemeral app-server thread. Never issue turn/start."""
    with (cwd.parent / "codex-startup.log").open("x") as log:
        process = subprocess.Popen(
            [command, "app-server", "--listen", "stdio://"],
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
        )
        sequence = 0

        def send(method, params):
            nonlocal sequence
            sequence += 1
            request = {"method": method, "params": params}
            if method != "initialized":
                request["id"] = sequence
            print(json.dumps(request), file=process.stdin, flush=True)
            if "id" in request:
                for line in process.stdout:
                    response = json.loads(line)
                    if response.get("id") == sequence:
                        if "result" not in response:
                            raise ValueError("Client refused " + method)
                        return response["result"]
                raise ValueError("Client closed before " + method)

        try:
            send(
                "initialize",
                {
                    "clientInfo": {"name": "expcon_discovery", "version": "1"},
                    "capabilities": {"experimentalApi": True},
                },
            )
            send("initialized", {})
            thread = send(
                "thread/start",
                {
                    "ephemeral": True,
                    "cwd": str(cwd),
                    "approvalPolicy": "on-request",
                    "sandbox": "read-only",
                },
            )
            result = send(
                "mcpServerStatus/list", {"serverName": "expcon", "detail": "full"}
            )
            (row,) = (row for row in result["data"] if row["name"] == "expcon")
            normalized = {
                name: {key: tool[key] for key in ("inputSchema", "outputSchema")}
                for name, tool in row["tools"].items()
            }
            if row.get("toolsError") or normalized != catalog["tools"]:
                raise ValueError("Codex catalog does not match the checkout")

            def call(tool, **arguments):
                response = send(
                    "mcpServer/tool/call",
                    {
                        "threadId": thread["thread"]["id"],
                        "server": "expcon",
                        "tool": tool,
                        "arguments": arguments,
                    },
                )
                payload = response.get("structuredContent")
                if (
                    response.get("isError")
                    or not isinstance(payload, dict)
                    or payload.get("status") == "ERROR"
                ):
                    raise ValueError("Codex could not read " + tool)
                return payload

            decisions = checked_decisions(call, demo, cwd, catalog, version)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
    return {
        "status": "PASS",
        "tools": len(normalized),
        "input_and_output_schemas_match": True,
        "server_info_version": row["serverInfo"]["version"],
        "recovered_decisions": decisions,
        "controller_version": version,
    }


def run(root, executable):
    codex, claude = shutil.which("codex"), shutil.which("claude")
    if not codex or not claude or not executable.is_file():
        raise ValueError("Requires installed codex, claude and an absolute expcon-mcp")
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name in ("home", "codex", "claude"):
        (root / name).mkdir()
    cwd = root / "research"
    env = {
        "HOME": str(root / "home"),
        "PATH": os.environ["PATH"],
        "CODEX_HOME": str(root / "codex"),
        "CLAUDE_CONFIG_DIR": str(root / "claude"),
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
    }

    def client(*args, directory=cwd):
        return subprocess.run(
            args,
            env=env,
            cwd=directory,
            check=True,
            timeout=40,
            text=True,
            capture_output=True,
        ).stdout.strip()

    demo = json.loads(
        client(
            executable.with_name("expcon"),
            "demo",
            "--workspace",
            str(cwd),
            "--json",
            directory=root,
        )
    )
    server = ["expcon", "--", str(executable), "--stdio", "--workspace", str(cwd)]
    catalog = json.loads(CATALOG.read_bytes())
    versions = json.loads(
        client(
            executable.with_name("python"),
            "-I",
            "-B",
            "-c",
            "import json,importlib.metadata as m; "
            "print(json.dumps({k:m.version(k) for k in ('mcp','expcon')}))",
        )
    )
    client(codex, "mcp", "add", *server)
    info = json.loads(client(codex, "mcp", "get", "expcon", "--json"))
    if (
        not info["enabled"]
        or info["transport"]["type"] != "stdio"
        or info["transport"]["command"] != str(executable)
        or info["transport"]["args"] != server[3:]
    ):
        raise ValueError("Codex stdio configuration missing")
    discovery = codex_discover(codex, cwd, env, catalog, demo, versions["expcon"])
    client(claude, "mcp", "add", "--transport", "stdio", *server)
    status = client(claude, "mcp", "get", "expcon")
    if "Status: ✔ Connected" not in {line.strip() for line in status.splitlines()}:
        raise ValueError("Claude Code did not report a connection")
    return {
        "installed_distributions": versions,
        "catalog_sha256": hashlib.sha256(CATALOG.read_bytes()).hexdigest(),
        "tool_schema": catalog["capabilities"]["tool_schema"],
        "codex": {"client": client(codex, "--version"), **discovery},
        "claude": {"client": client(claude, "--version"), "reported_connected": True},
        "transport": "stdio",
        "model_turns": 0,
    }


if __name__ == "__main__":
    import signal

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    parser.add_argument("server", type=Path)
    args = parser.parse_args()

    def timeout(*_):
        raise TimeoutError("Client check timed out")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(120)
    print(
        json.dumps(
            run(args.new_directory.resolve(), args.server.absolute()),
            sort_keys=True,
            indent=2,
        )
    )
