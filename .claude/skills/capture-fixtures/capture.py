"""Capture a live MCP tool output as a golden fixture JSON file.

Spawns one MCP server from SERVER_REGISTRY, calls one tool, and writes
{"tool", "captured_at", "output"} to --out. When the golden tests load it,
created_at and updated_at in the output move by the time since captured_at.

Run from the repo root (server commands use repo-relative paths):

    uv run python .claude/skills/capture-fixtures/capture.py \
        homebrew-mcp list_outdated --out evals/golden/brewmaster/outdated_packages.json

    op run --env-file=op.env -- uv run python .claude/skills/capture-fixtures/capture.py \
        github-mcp <tool> '<json-args>' --out evals/golden/pr_queue/<name>.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from morning_agents.config import SERVER_REGISTRY
from morning_agents.skills.mcp_utils import call_tool, parse_tool_result


async def capture(server: str, tool: str, arguments: dict) -> dict:
    params = SERVER_REGISTRY[server]
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await call_tool(session, tool, arguments)
    return parse_tool_result(result)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", choices=sorted(SERVER_REGISTRY))
    parser.add_argument("tool")
    parser.add_argument("arguments", nargs="?", default="{}", help="JSON tool arguments")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    output = asyncio.run(capture(args.server, args.tool, json.loads(args.arguments)))
    fixture = {
        "tool": args.tool,
        "captured_at": datetime.now(tz=timezone.utc).isoformat(),
        "output": output,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(fixture, indent=2) + "\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
