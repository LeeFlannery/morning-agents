"""Common mistakes get one readable line, never a traceback. No API calls."""
from __future__ import annotations

import asyncio
import logging

import anthropic
import httpx
import pytest
from typer.testing import CliRunner

from morning_agents import cli
from morning_agents.agents.base import BaseAgent
from morning_agents.orchestrator.dag_executor import execute_dag
from morning_agents.skills.mcp_utils import ToolError


@pytest.mark.parametrize("args", [["show", "nope"], ["diff", "nope"], ["diff", "real", "--run-b", "nope"]])
def test_an_unknown_run_id_is_named(args, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "RUNS_DIR", tmp_path)
    real_load = cli.load_briefing
    monkeypatch.setattr(cli, "load_briefing", lambda p: None if p.stem == "real" else real_load(p))
    result = CliRunner().invoke(cli.app, args)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "Run not found: nope" in result.output


class Broken(BaseAgent):
    name = display_name = "a"
    mcp_servers: list[str] = []
    error: Exception

    def get_system_prompt(self) -> str:
        return ""

    async def run(self, sessions, upstream=None):
        raise self.error


async def _error_from(error: Exception) -> str:
    agent = Broken()
    agent.error = error
    result = await execute_dag({"a": agent}, {}, asyncio.Semaphore(1))
    return result.results["a"].error


async def test_a_missing_key_is_named_without_a_traceback(caplog) -> None:
    client = anthropic.AsyncAnthropic(api_key="")
    with pytest.raises(TypeError) as missing:
        await client.messages.create(model="m", max_tokens=1, messages=[])
    assert await _error_from(missing.value) == "ANTHROPIC_API_KEY not set"
    assert not any(r.exc_info for r in caplog.records)


async def test_a_rejected_key_has_no_traceback(caplog) -> None:
    request = httpx.Request("POST", "https://api.anthropic.com")
    rejected = anthropic.AuthenticationError(
        "401 invalid x-api-key", response=httpx.Response(401, request=request), body=None
    )
    assert "invalid x-api-key" in await _error_from(rejected)
    assert "brew broke" in await _error_from(ToolError("brew broke"))
    assert not any(r.exc_info for r in caplog.records)


async def test_a_real_bug_keeps_its_traceback(caplog) -> None:
    caplog.set_level(logging.ERROR)
    assert await _error_from(TypeError("oops")) == "Unhandled error: TypeError: oops"
    assert any(r.exc_info for r in caplog.records)
