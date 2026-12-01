"""Starts the connector over stdio, lists its tools and calls show_rules. No model involved.

    .venv/bin/python scripts/smoke_connector.py recordings/state
"""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parent.parent


async def main(state: str):
    params = StdioServerParameters(command=sys.executable, args=["-m", "connector.server", "--state", state], cwd=str(ROOT))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("tools:", ", ".join(t.name for t in tools.tools))
            res = await s.call_tool("show_rules", {"brand": "Ostra Linen"})
            body = json.loads(res.content[0].text)
            print("active rules:", [x["id"] for x in body["active"]], "pending:", len(body["pending"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: smoke_connector.py <state folder>")
    asyncio.run(main(sys.argv[1]))
