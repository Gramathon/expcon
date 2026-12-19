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
                assert catalog["tools"] == {
                    tool.name: {
                        "inputSchema": tool.inputSchema,
                        "outputSchema": tool.outputSchema,
                    }
                    for tool in tools.tools
                }
                assert {
                    "experiment_freeze",
                    "experiment_review",
                    "campaign_run",
                    "campaign_checkpoint",
                    "research_prior",
                    "experiment_resources",
                    "experiment_stop",
                } <= names
                assert len(names) == 34
                assert "verifier_install" not in names
                result = await client.call_tool("expcon_doctor", {})
                assert not result.isError
                data = result.structuredContent
                assert data["version"] == version("expcon")
                assert data["workspace"] == workspace
                assert data["protocol"]["tool_schema"] == "expcon-tools-v2"
                assert data["protocol"] == catalog["capabilities"]
                schema = await client.call_tool(
                    "expcon_schema", {"name": "campaign-v1"}
                )
                assert (
                    schema.structuredContent["properties"]["schema_version"]["const"]
                    == 1
                )
                blocked = await client.call_tool(
                    "campaign_inspect", {"campaign_id": "absent"}
                )
                assert blocked.structuredContent["code"] == "RECORD_NOT_FOUND"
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
