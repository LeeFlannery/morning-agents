"""What the terminal shows, and how a run is counted. No API calls."""
from __future__ import annotations

import io

from rich.console import Console

from evals.mocks import StubAgent, load_upstream_fixture
from evals.suites import GOLDEN
from morning_agents import cli
from morning_agents.agents.cross_ref import CrossRefAgent
from morning_agents.contracts.models import AgentResult, AgentStatus
from morning_agents.orchestrator import Orchestrator

UPSTREAM = load_upstream_fixture(str(GOLDEN / "cross_ref/upstream_results.json"))


class _Frozen(StubAgent):
    async def run(self, sessions, upstream=None) -> AgentResult:
        return UPSTREAM[self.name].model_copy(deep=True)


class DevEnv(_Frozen):
    name = "devenv"
    display_name = "DevEnv"


class PRQueue(_Frozen):
    name = "pr_queue"
    display_name = "PR Queue"


class BrokenBrew(StubAgent):
    name = "brewmaster"
    display_name = "Brewmaster"
    status = AgentStatus.error
    error = "brew [x] not available"


async def _briefing():
    return await Orchestrator([BrokenBrew, DevEnv, PRQueue, CrossRefAgent], persist=False).run()


async def test_a_partial_agent_is_counted() -> None:
    summary = (await _briefing()).summary
    assert (summary.agents_succeeded, summary.agents_partial, summary.agents_failed) == (2, 1, 1)
    assert summary.agents_run == 4


def _rendered(monkeypatch, briefing) -> str:
    out = io.StringIO()
    monkeypatch.setattr(cli, "console", Console(file=out, width=1000))
    cli._render(briefing)
    return out.getvalue()


async def test_terminal_output(monkeypatch) -> None:
    briefing = await _briefing()
    text = _rendered(monkeypatch, briefing)

    [xref] = briefing.cross_references
    assert text.count(xref.title) == 1
    assert "PARTIAL: Ran without: brewmaster" in text
    assert "ERROR: brew [x] not available" in text  # brackets are text, not Rich markup


async def test_only_a_successful_agent_says_no_findings(monkeypatch) -> None:
    briefing = await _briefing()
    [xref] = [r for r in briefing.agent_results if r.agent_name == "cross_ref"]
    xref.findings = []
    assert "No findings" not in _rendered(monkeypatch, briefing)  # it is partial
    xref.status = AgentStatus.success
    assert _rendered(monkeypatch, briefing).count("No findings") == 1


async def test_quiet_leaves_out_the_detail(monkeypatch) -> None:
    briefing = await _briefing()
    [xref] = briefing.cross_references
    assert xref.detail in _rendered(monkeypatch, briefing)
    briefing.config.quiet_mode = True
    text = _rendered(monkeypatch, briefing)
    assert xref.title in text and xref.detail not in text
