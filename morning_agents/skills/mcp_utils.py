from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp import ClientSession

MCP_TOOL_TIMEOUT = 30.0  # seconds


def strip_fences(text: str) -> str:
    """Strip markdown code fences from a string if present."""
    if not text.strip().startswith("```"):
        return text
    return "\n".join(
        line for line in text.splitlines()
        if not line.strip().startswith("```")
    )


def extract_json(text: str) -> Any:
    """Parse the JSON value in a model reply, ignoring anything around it.

    Models sometimes wrap JSON in code fences or add a sentence before or
    after it. This parses from the first "{" or "[" and ignores what follows
    the value. Raises json.JSONDecodeError if that value is missing or cut off.
    """
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        raise json.JSONDecodeError("No JSON value found", text, 0)
    value, _ = json.JSONDecoder().raw_decode(text, min(starts))
    return value


def parse_failure_message(response: Any) -> str:
    """Describe a model reply that extract_json could not parse."""
    text = response.content[0].text if response.content else ""
    if response.stop_reason == "max_tokens":
        return (
            "Claude's reply was cut off at the max_tokens limit before the JSON ended. "
            f"Raise max_tokens for this agent. Reply began: {text[:120]}"
        )
    return f"Failed to parse Claude response as JSON (stop_reason={response.stop_reason}): {text[:200]}"


class ToolError(Exception):
    """An MCP tool reported an error in place of a result."""


def parse_tool_result(result: Any) -> dict:
    """Parse a JSON MCP tool result, stripping markdown fences if present."""
    if getattr(result, "isError", False):
        raise ToolError(result.content[0].text[:200] if result.content else "the tool returned an error")
    return json.loads(strip_fences(result.content[0].text))


async def call_tool(
    session: ClientSession,
    tool_name: str,
    arguments: dict,
    timeout: float = MCP_TOOL_TIMEOUT,
) -> Any:
    """Call an MCP tool with timeout and 1 retry on transient failure."""
    last_exc: BaseException | None = None
    for attempt in range(2):
        try:
            return await asyncio.wait_for(
                session.call_tool(tool_name, arguments),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            last_exc = TimeoutError(
                f"Tool '{tool_name}' timed out after {timeout}s "
                f"(attempt {attempt + 1}/2)"
            )
        except Exception as e:
            if attempt == 0:
                await asyncio.sleep(1.0)
                last_exc = e
            else:
                raise
    raise last_exc  # type: ignore[misc]
