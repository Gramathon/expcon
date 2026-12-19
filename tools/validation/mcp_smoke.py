"""Initialize an installed stdio server and invoke its actual diagnostic tool."""

import asyncio
import json
import os
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def require(condition, label):
    if not condition:
        raise ValueError("Validation failed for " + label)


async def main():
    with tempfile.TemporaryDirectory(prefix="expcon-installed-mcp-") as workspace:
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONPATH", None)
        params = StdioServerParameters(
            command=str(Path(sys.executable).parent / "expcon-mcp"),
            args=["--stdio", "--workspace", workspace],
            env=env,
        )
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                tools = await client.list_tools()
                names = {t.name for t in tools.tools}
                snapshot = (
                    Path(__file__).resolve().parents[2]
                    / "docs/agent-integrations/expcon-tools-v2.json"
                )
                catalog = json.loads(snapshot.read_text())
                require(
                    catalog["tools"]
                    == {
                        tool.name: {
                            "inputSchema": tool.inputSchema,
                            "outputSchema": tool.outputSchema,
                        }
                        for tool in tools.tools
                    },
                    "installed MCP catalog",
                )
                require(
                    {
                        "experiment_freeze",
                        "experiment_review",
                        "campaign_run",
                        "campaign_checkpoint",
                        "research_prior",
                        "experiment_resources",
                        "experiment_stop",
                    }
                    <= names,
                    "research controls",
                )
                require(len(names) == 34, "tool count")
                require("verifier_install" not in names, "operator-only provisioning")
                result = await client.call_tool("expcon_doctor", {})
                require(not result.isError, "doctor response")
                data = result.structuredContent
                require(data["version"] == version("expcon"), "controller version")
                require(data["workspace"] == workspace, "client workspace")
                require(
                    data["protocol"]["tool_schema"] == "expcon-tools-v2", "tool schema"
                )
                require(data["protocol"] == catalog["capabilities"], "capabilities")
                schema = await client.call_tool(
                    "expcon_schema", {"name": "campaign-v1"}
                )
                require(
                    schema.structuredContent["properties"]["schema_version"]["const"]
                    == 1,
                    "campaign schema",
                )
                blocked = await client.call_tool(
                    "campaign_inspect", {"campaign_id": "absent"}
                )
                require(
                    blocked.structuredContent["code"] == "RECORD_NOT_FOUND",
                    "missing record diagnostic",
                )
                print(
                    json.dumps(
                        {
                            "status": "PASS",
                            "version": data["version"],
                            "transport": "stdio",
                            "tools": len(names),
                            "tool_schema": data["protocol"]["tool_schema"],
                        }
                    )
                )


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), timeout=30))
