"""The golden suites. Pytest and `morning-agents eval` both run them from here.

A suite is one agent, the frozen tool output it reads, and the criteria the
judge grades its writing against. Everything the agent's code decides, such as
versions and severities, is checked for free in evals/test_frozen_facts.py.
"""
from __future__ import annotations

import json
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import yaml

from evals.coverage import missing_packages
from evals.judge import CheckResult, judge_agent_output
from evals.mocks import ByArguments, MockMCPSession
from morning_agents.agents import pr_queue
from morning_agents.cli import _AGENTS
from morning_agents.contracts.models import AgentResult, AgentStatus

GOLDEN = Path(__file__).resolve().parent / "golden"

# The user the PR Queue fixtures were written for.
FIXTURE_USERNAME = "lee"


@dataclass(frozen=True)
class Suite:
    folder: str
    agent: str
    server: str

    @property
    def fixtures(self) -> dict[str, Any]:
        return load_fixtures(self.folder)

    @property
    def criteria(self) -> dict:
        return yaml.safe_load((GOLDEN / self.folder / "criteria.yaml").read_text())


BREWMASTER = Suite("brewmaster", "brewmaster", "homebrew-mcp")
BREWMASTER_LONG = Suite("brewmaster_long", "brewmaster", "homebrew-mcp")
DEVENV = Suite("devenv", "devenv", "devenv-mcp")
PR_QUEUE = Suite("pr_queue", "pr_queue", "github-mcp")

JUDGED = (BREWMASTER, DEVENV, PR_QUEUE)
# BREWMASTER_LONG has no criteria: its checks are counted in plain Python.
ALL = (*JUDGED, BREWMASTER_LONG)


def _shift_dates(value: Any, by) -> Any:
    """Move every created_at and updated_at, so a PR frozen at 5 days old stays 5 days old."""
    if isinstance(value, list):
        return [_shift_dates(v, by) for v in value]
    if isinstance(value, dict):
        return {
            k: (datetime.fromisoformat(v) + by).isoformat()
            if k in ("created_at", "updated_at") and isinstance(v, str)
            else _shift_dates(v, by)
            for k, v in value.items()
        }
    return value


def load_fixtures(folder: str) -> dict[str, Any]:
    """Frozen tool outputs by tool name, with dates moved to match today."""
    fixtures: dict[str, Any] = {}
    for path in sorted((GOLDEN / folder).glob("*.json")):
        data = json.loads(path.read_text())
        if "tool" not in data:  # several tools in one file
            fixtures.update(data)
            continue
        output = data["output"]
        if captured_at := data.get("captured_at"):
            output = _shift_dates(output, datetime.now(timezone.utc) - datetime.fromisoformat(captured_at))
        if match := data.get("when_arguments_contain"):
            fixtures.setdefault(data["tool"], ByArguments()).outputs[match] = output
        else:
            fixtures[data["tool"]] = output
    return fixtures


async def run_agent(suite: Suite) -> AgentResult:
    """Run the suite's real agent on its frozen input."""
    # Only PR Queue is patched: suites run at the same time, and one finishing
    # must not undo the patch another still needs.
    as_user = patch.object(pr_queue, "GITHUB_USERNAME", FIXTURE_USERNAME) if suite is PR_QUEUE else nullcontext()
    with as_user:
        result = await _AGENTS[suite.agent]().run({suite.server: MockMCPSession(suite.fixtures)})
    result.compute_summary()
    return result


async def grade(suite: Suite, result: AgentResult, *, recheck_failures: bool = True) -> list[CheckResult]:
    """Have the judge grade a result against the suite's criteria."""
    frozen = {
        tool: output.outputs if isinstance(output, ByArguments) else output
        for tool, output in suite.fixtures.items()
    }
    return await judge_agent_output(
        agent_name=suite.agent,
        findings=[f.model_dump() for f in result.findings],
        criteria=suite.criteria,
        frozen_input=frozen,
        recheck_failures=recheck_failures,
    )


def without_detail(result: AgentResult) -> list[str]:
    """Titles of findings Claude wrote nothing for."""
    placeholders = {"", pr_queue.REVIEW_FALLBACK, pr_queue.OWN_FALLBACK}
    return [f.title for f in result.findings if f.detail.strip() in placeholders]


async def check_suite(suite: Suite) -> list[CheckResult]:
    """Run the suite's agent and every check on it. All of them have to pass."""
    result = await run_agent(suite)
    if result.status != AgentStatus.success:
        return [CheckResult("agent-ran", False, result.error or result.status.value)]
    empty = without_detail(result)
    checks = [CheckResult("every-finding-has-detail", not empty, ", ".join(empty))]
    if suite in JUDGED:
        return checks + await grade(suite, result)
    missing = missing_packages(suite.fixtures["list_outdated"], result)
    return [CheckResult("every-package-reported", not missing, ", ".join(missing)), *checks]
