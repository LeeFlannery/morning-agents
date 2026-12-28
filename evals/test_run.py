"""A whole run, from the command line and from the orchestrator. Fake agents, no API calls."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import pytest
from typer.testing import CliRunner

from morning_agents import cli
from morning_agents.agents.base import BaseAgent
from morning_agents.contracts.models import AgentResult, AgentStatus, BriefingOutput
from morning_agents.orchestrator import Orchestrator
from morning_agents.orchestrator.dag_executor import DAGExecutionError
from morning_agents.orchestrator.server_manager import ServerManager
from morning_agents.persistence import persist_briefing


class Good(BaseAgent):
    name = "good"
    display_name = "Good"
    mcp_servers: list[str] = []
    status = AgentStatus.success

    def get_system_prompt(self) -> str:
        return ""

    async def run(self, sessions, upstream=None) -> AgentResult:
        now = datetime.now(timezone.utc)
        return AgentResult(
            agent_name=self.name, agent_display_name=self.display_name, status=self.status,
            started_at=now, completed_at=now, duration_ms=0,
            error="broke" if self.status == AgentStatus.error else None,
        )


class Bad(Good):
    name = "bad"
    display_name = "Bad"
    status = AgentStatus.error


@pytest.fixture
def run_cli(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # runs/ is relative to the working directory
    monkeypatch.setattr(cli, "_AGENTS", {"good": Good, "bad": Bad})
    return lambda *args: CliRunner().invoke(cli.app, list(args))


@pytest.mark.parametrize("flags", [[], ["--json"]])
def test_a_good_run_exits_0_and_prints_only_json_on_stdout(run_cli, flags) -> None:
    result = run_cli("--agent", "good", *flags)
    assert result.exit_code == 0
    assert BriefingOutput.model_validate_json(result.stdout).summary.agents_succeeded == 1


def test_a_failed_agent_exits_1_and_still_prints_the_json(run_cli) -> None:
    result = run_cli("--agent", "good", "--agent", "bad")
    assert result.exit_code == 1
    assert json.loads(result.stdout)["summary"]["agents_failed"] == 1


def test_a_run_is_saved_unless_told_not_to(run_cli, tmp_path) -> None:
    run_cli("--agent", "good", "--no-persist")
    assert not (tmp_path / "runs").exists()
    printed = BriefingOutput.model_validate_json(run_cli("--agent", "good").stdout)
    [saved] = (tmp_path / "runs").glob("*.json")
    assert BriefingOutput.model_validate_json(saved.read_text()) == printed


async def _save(agent: type[BaseAgent], run_id: str, runs_dir) -> None:
    briefing = await Orchestrator([agent], persist=False).run()
    briefing.agent_results[0].agent_name = "same"
    persist_briefing(briefing.model_copy(update={"briefing_id": run_id}), runs_dir)


def test_diff_exits_1_only_on_a_critical_regression(run_cli, tmp_path) -> None:
    asyncio.run(_save(Good, "brief-1", tmp_path / "runs"))
    asyncio.run(_save(Bad, "brief-2", tmp_path / "runs"))
    assert run_cli("diff", "brief-1", "--run-b", "brief-1").exit_code == 0
    worse = run_cli("diff", "brief-1")  # against the latest run
    assert worse.exit_code == 1
    assert "1 critical" in worse.output


@pytest.mark.parametrize("parallel, expected", [(True, 2), (False, 1)])
async def test_parallel_decides_how_many_agents_run_at_once(parallel, expected) -> None:
    running = most = 0

    class First(Good):
        name = "first"

        async def run(self, sessions, upstream=None) -> AgentResult:
            nonlocal running, most
            running += 1
            most = max(most, running)
            await asyncio.sleep(0.02)
            running -= 1
            return await super().run(sessions, upstream)

    class Second(First):
        name = "second"

    await Orchestrator([First, Second], parallel=parallel, persist=False).run()
    assert most == expected


async def test_servers_are_shut_down_even_when_the_run_fails(monkeypatch) -> None:
    class Loop(Good):
        name = "loop"
        depends_on = ["loop"]

    stops = []

    async def shutdown(self) -> None:
        stops.append(self)

    monkeypatch.setattr(ServerManager, "shutdown", shutdown)
    await Orchestrator([Good], persist=False).run()
    assert len(stops) == 1
    with pytest.raises(DAGExecutionError):
        await Orchestrator([Loop], persist=False).run()
    assert len(stops) == 2


def test_both_local_servers_are_started_with_the_users_path() -> None:
    """As `uv run` starts us: this project's .venv/bin first on PATH."""
    script = (
        "import json; from morning_agents.config import SERVER_REGISTRY as r;"
        "print(json.dumps([r[n].env['PATH'] for n in ('homebrew-mcp', 'devenv-mcp')]))"
    )
    path = os.pathsep.join([os.path.join(sys.prefix, "bin"), "/Users/me/bin", "/usr/bin"])
    out = subprocess.run(
        [sys.executable, "-c", script], env={**os.environ, "PATH": path}, capture_output=True, text=True, check=True
    )
    assert json.loads(out.stdout) == ["/Users/me/bin:/usr/bin"] * 2
