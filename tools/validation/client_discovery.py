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


def codex_discover(command, cwd, env, catalog):
    """Ask the Codex app server for the actual tools without creating a turn."""
    requests = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "clientInfo": {"name": "expcon_discovery", "version": "1"},
                "capabilities": {"experimentalApi": True},
            },
        },
        {"method": "initialized", "params": {}},
        {
            "id": 2,
            "method": "mcpServerStatus/list",
            "params": {"serverName": "expcon", "detail": "full"},
        },
    ]
    # Send the notification only after initialization has completed.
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
        try:
            for request in requests:
                print(json.dumps(request), file=process.stdin, flush=True)
                if "id" not in request:
                    continue
                for line in process.stdout:
                    response = json.loads(line)
                    if response.get("id") == request["id"]:
                        if "result" not in response:
                            raise ValueError("Client refused " + request["method"])
                        result = response["result"]
                        break
                else:
                    raise ValueError("Client closed before " + request["method"])
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
    (row,) = (row for row in result["data"] if row["name"] == "expcon")
    normalized = {
        name: {key: tool[key] for key in ("inputSchema", "outputSchema")}
        for name, tool in row["tools"].items()
    }
    if row.get("toolsError") or normalized != catalog["tools"]:
        raise ValueError("Codex catalog does not match the checkout")
    return {
        "status": "PASS",
        "tools": len(normalized),
        "input_and_output_schemas_match": True,
        "server_info_version": row["serverInfo"]["version"],
    }


def run(root, executable):
    codex, claude = shutil.which("codex"), shutil.which("claude")
    if not codex or not claude or not executable.is_file():
        raise ValueError("Requires installed codex, claude and an absolute expcon-mcp")
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name in ("home", "codex", "claude", "research"):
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

    def client(*args):
        return subprocess.run(
            args,
            env=env,
            cwd=cwd,
            check=True,
            timeout=40,
            text=True,
            capture_output=True,
        ).stdout.strip()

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
    discovery = codex_discover(codex, cwd, env, catalog)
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
