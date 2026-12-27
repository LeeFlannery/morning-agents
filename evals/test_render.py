"""What the terminal shows, and how a run is counted. No API calls."""
from __future__ import annotations

import io
from datetime import datetime, timezone

from rich.console import Console

from evals.mocks import load_upstream_fixture
from evals.suites import GOLDEN
from morning_agents import cli
from morning_agents.agents.base import BaseAgent
from morning_agents.agents.cross_ref import CrossRefAgent
from morning_agents.contracts.models import AgentResult, AgentStatus
from morning_agents.orchestrator import Orchestrator

UPSTREAM = load_upstream_fixture(str(GOLDEN / "cross_ref/upstream_results.json"))


class _Frozen(BaseAgent):
    name = "frozen"
    display_name = "Frozen"
    mcp_servers: list[str] = []

    def get_system_prompt(self) -> str:
        return ""

    async def run(self, sessions, upstream=None) -> AgentResult:
        return UPSTREAM[self.name].model_copy(deep=True)


class DevEnv(_Frozen):
    name = "devenv"
    display_name = "DevEnv"


class PRQueue(_Frozen):
    name = "pr_queue"
    display_name = "PR Queue"


class BrokenBrew(_Frozen):
    name = "brewmaster"
    display_name = "Brewmaster"

    async def run(self, sessions, upstream=None) -> AgentResult:
        now = datetime.now(timezone.utc)
        return AgentResult(
            agent_name=self.name, agent_display_name=self.display_name, status=AgentStatus.error,
            started_at=now, completed_at=now, duration_ms=0, error="brew [x] not available",
        )


async def _briefing():
    return await Orchestrator([BrokenBrew, DevEnv, PRQueue, CrossRefAgent], persist=False).run()


async def test_a_partial_agent_is_counted() -> None:
    summary = (await _briefing()).summary
    assert (summary.agents_succeeded, summary.agents_partial, summary.agents_failed) == (2, 1, 1)
    assert summary.agents_run == 4


async def test_terminal_output(monkeypatch) -> None:
    out = io.StringIO()
    monkeypatch.setattr(cli, "console", Console(file=out, width=200))
    briefing = await _briefing()
    cli._render(briefing)
    text = out.getvalue()

    [xref] = briefing.cross_references
    assert text.count(xref.title) == 1
    assert "PARTIAL: Ran without: brewmaster" in text
    assert "ERROR: brew [x] not available" in text  # brackets are text, not Rich markup
