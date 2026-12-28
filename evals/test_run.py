"""Whole runs, and the commands that read saved runs or run the evals. Fake agents, no API calls."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import pytest
from typer.testing import CliRunner

from evals import suites
from evals.judge import CheckResult
from evals.mocks import StubAgent
from morning_agents import cli
from morning_agents.contracts.models import AgentResult, AgentStatus, BriefingOutput
from morning_agents.orchestrator import Orchestrator
from morning_agents.orchestrator.dag_executor import DAGExecutionError
from morning_agents.orchestrator.server_manager import ServerManager
from morning_agents.persistence import persist_briefing


class Good(StubAgent):
    name = "good"


class Bad(StubAgent):
    name = "bad"
    status = AgentStatus.error


class Partial(StubAgent):
    name = "partial"
    status = AgentStatus.partial


@pytest.fixture
def run_cli(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # runs/ is relative to the working directory
    monkeypatch.setattr(cli, "_AGENTS", {"good": Good, "bad": Bad, "partial": Partial})
    return lambda *args: CliRunner().invoke(cli.app, list(args))


@pytest.mark.parametrize("flags, rendered", [([], True), (["--json"], False)])
def test_a_good_run_exits_0_and_prints_only_json_on_stdout(run_cli, flags, rendered) -> None:
    result = run_cli("--agent", "good", *flags)
    assert result.exit_code == 0
    assert BriefingOutput.model_validate_json(result.stdout).summary.agents_succeeded == 1
    assert ("Morning Briefing" in result.stderr) is rendered


@pytest.mark.parametrize("agent, exit_code, counted", [("bad", 1, "agents_failed"), ("partial", 0, "agents_partial")])
def test_only_a_failed_agent_exits_1_and_the_json_is_still_printed(run_cli, agent, exit_code, counted) -> None:
    result = run_cli("--agent", "good", "--agent", agent)
    assert result.exit_code == exit_code
    assert json.loads(result.stdout)["summary"][counted] == 1


def test_a_run_is_saved_unless_told_not_to(run_cli, tmp_path) -> None:
    run_cli("--agent", "good", "--no-persist")
    assert not (tmp_path / "runs").exists()
    printed = BriefingOutput.model_validate_json(run_cli("--agent", "good").stdout)
    [saved] = (tmp_path / "runs").glob("*.json")
    assert BriefingOutput.model_validate_json(saved.read_text()) == printed


def test_history_lists_the_newest_runs_up_to_the_limit(run_cli, tmp_path) -> None:
    briefing = asyncio.run(Orchestrator([Good], persist=False).run())
    for day in (1, 2, 3):
        generated = datetime(2026, 1, day, tzinfo=timezone.utc)
        run = briefing.model_copy(update={"briefing_id": f"brief-2026-01-0{day}-070000", "generated_at": generated})
        persist_briefing(run, tmp_path / "runs")
    output = run_cli("history", "--limit", "2").output
    assert "brief-2026-01-03-070000" in output and "brief-2026-01-02-070000" in output
    assert "2026-01-01" not in output
    assert run_cli("show", "brief-2026-01-03-070000").exit_code == 0  # an ID from the list works


def test_diff_exits_1_only_on_a_critical_regression(run_cli, tmp_path) -> None:
    class Later(Good):
        name = "later"
        depends_on = ["good"]

    class NowFails(Good):  # still called "good", so diff compares it with the run where it worked
        status = AgentStatus.error

    for run_id, agents in [("brief-1", [Good]), ("brief-2", [Good, Later]), ("brief-3", [NowFails])]:
        briefing = asyncio.run(Orchestrator(agents, persist=False).run())
        persist_briefing(briefing.model_copy(update={"briefing_id": run_id}), tmp_path / "runs")

    warned = run_cli("diff", "brief-1", "--run-b", "brief-2")
    assert "(0 critical, 1 warning)" in warned.output
    assert warned.exit_code == 0
    failed = run_cli("diff", "brief-1")  # against the latest run
    assert "(1 critical, 0 warning)" in failed.output
    assert failed.exit_code == 1


def test_eval_counts_and_names_a_failed_check(monkeypatch) -> None:
    async def check_suite(suite) -> list[CheckResult]:
        return [CheckResult("fine", True, ""), CheckResult("broken", False, f"bad {suite.folder}")]

    monkeypatch.setattr(suites, "check_suite", check_suite)
    output = CliRunner().invoke(cli.app, ["eval"]).output
    for suite in suites.ALL:
        assert f"{suite.folder}  1/2" in output
        assert f"broken: bad {suite.folder}" in output
    assert f"Overall: {len(suites.ALL)}/{2 * len(suites.ALL)}" in output


@pytest.mark.parametrize("flags, expected", [([], 2), (["--no-parallel"], 1)])
def test_no_parallel_runs_one_agent_at_a_time(run_cli, monkeypatch, flags, expected) -> None:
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

    monkeypatch.setattr(cli, "_AGENTS", {"first": First, "second": Second})
    assert run_cli("--agent", "first", "--agent", "second", "--no-persist", *flags).exit_code == 0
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
