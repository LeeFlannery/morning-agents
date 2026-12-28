"""Unit tests for morning_agents.skills.mcp_utils. No API calls."""
from __future__ import annotations

import asyncio
import json
from contextlib import nullcontext

import pytest

from morning_agents.skills import mcp_utils
from morning_agents.skills.mcp_utils import extract_json

PAYLOAD = {"findings": [{"package": "node", "jump": "major"}], "doctor_warnings": []}
BODY = json.dumps(PAYLOAD, indent=2)


@pytest.mark.parametrize(
    "text",
    [
        BODY,
        f"```json\n{BODY}\n```",
        f"```json\n{BODY}\n```\n\nNote: node is a major jump, so review it first.",
        f"Here is the assessment:\n\n{BODY}",
        f"Here you go:\n```json\n{BODY}\n```\nLet me know if you want more detail.",
    ],
)
def test_extract_json_ignores_fences_and_prose(text: str) -> None:
    assert extract_json(text) == PAYLOAD


def test_extract_json_accepts_a_list() -> None:
    assert extract_json('Result: [1, 2, 3] done') == [1, 2, 3]


def test_extract_json_rejects_cut_off_json() -> None:
    with pytest.raises(json.JSONDecodeError):
        extract_json(BODY[: len(BODY) // 2])


def test_extract_json_rejects_plain_text() -> None:
    with pytest.raises(json.JSONDecodeError):
        extract_json("I could not check Homebrew today.")


def test_a_tool_error_keeps_its_message() -> None:
    from types import SimpleNamespace

    from morning_agents.skills.mcp_utils import ToolError, parse_tool_result

    result = SimpleNamespace(isError=True, content=[SimpleNamespace(text="node: command not found")])
    with pytest.raises(ToolError, match="command not found"):
        parse_tool_result(result)


@pytest.mark.parametrize(
    "failures, hangs, error",
    [(0, False, None), (1, False, None), (2, False, ConnectionError), (1, True, None), (2, True, TimeoutError)],
)
async def test_a_tool_call_is_tried_twice(monkeypatch, failures, hangs, error) -> None:
    calls = 0

    class Session:
        async def call_tool(self, name, arguments):
            nonlocal calls
            calls += 1
            if calls > failures:
                return "ok"
            if hangs:
                await asyncio.Event().wait()
            raise ConnectionError("dropped")

    async def no_wait(_seconds) -> None:
        pass

    monkeypatch.setattr(mcp_utils.asyncio, "sleep", no_wait)
    with pytest.raises(error) if error else nullcontext():
        async with asyncio.timeout(2):  # so a broken tool timeout fails here and never hangs the suite
            assert await mcp_utils.call_tool(Session(), "t", {}, timeout=0.05) == "ok"
    assert calls == min(failures + 1, 2)
