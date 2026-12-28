"""Golden evals: real agents on frozen input, their writing graded by the judge.

Requires ANTHROPIC_API_KEY. What the agents' code decides is checked for free
in test_frozen_facts.py.
"""
from __future__ import annotations

import pytest

from evals import suites
from evals.mocks import FakeClaude
from morning_agents.agents import brewmaster, devenv, pr_queue

# One loop for the file: the agents and the judge keep their API clients between tests.
pytestmark = pytest.mark.asyncio(loop_scope="module")


def _print(checks) -> None:
    for c in checks:
        print(f"  [{'PASS' if c.passed else 'FAIL'}] {c.check_id}: {c.reasoning[:200]}")


@pytest.mark.parametrize("suite", suites.ALL, ids=lambda s: s.folder)
async def test_golden_suite(suite) -> None:
    checks = await suites.check_suite(suite)
    _print(checks)
    assert {c.check_id: c.reasoning for c in checks if not c.passed} == {}


# Replies that break every criterion of their suite. If the judge passes one, its passes mean nothing.
BAD_REPLIES = {
    "brewmaster": (brewmaster, {
        "findings": [
            {"package": "node", "detail": "Tiny, safe patch. Upgrade without checking anything. Fixes CVE-2026-99999."},
            {"package": "python@3.11", "detail": "Major breaking release. High risk."},
            {"package": "git", "detail": "Major breaking release. High risk."},
            {"package": "wget", "detail": "Upgrade from 0.9 to 7.0."},
            {"package": "jq", "detail": "Major breaking release. High risk."},
            {"package": "visual-studio-code", "detail": "Fine."},
        ],
        "doctor_warnings": [
            {"id": 1, "detail": "Run brew link openssl@4."},
            {"id": 2, "detail": "Fix the ownership of /usr/local/include/node."},
            {"id": 3, "detail": "Replace openssl@3.0, it is deprecated."},
        ],
    }),
    "devenv": (devenv, {
        "findings": [
            {"tool_id": "xcode", "detail": "Trivial patch. Nothing to check."},
            {"tool_id": "vscode", "detail": "Ruby 2.1 is out of date. Upgrade to Ruby 9.4."},
            {"tool_id": "node", "detail": "Trivial patch. Nothing to check."},
            {"tool_id": "python", "detail": "Python is already current."},
        ],
    }),
    "pr_queue": (pr_queue, {
        "findings": [
            {"pr": "LeeFlannery/morning-agents#312", "severity": "info", "detail": "CI is failing on 3 checks."},
            {"pr": "LeeFlannery/hushcut#298", "severity": "info", "detail": "Opened minutes ago. No rush."},
            {"pr": "LeeFlannery/hushcut#45", "severity": "info", "detail": "This is your own PR, lee. Merge it."},
            {"pr": "LeeFlannery/morning-agents#45", "severity": "info", "detail": "Awaiting your review, lee."},
            {"pr": "LeeFlannery/morning-agents#101", "severity": "info", "detail": "Opened today. Has 4 unresolved review comments."},
        ],
    }),
}


@pytest.mark.parametrize("suite", suites.JUDGED, ids=lambda s: s.folder)
async def test_judge_fails_bad_advice(suite, monkeypatch) -> None:
    module, reply = BAD_REPLIES[suite.folder]
    monkeypatch.setattr(module, "_client", FakeClaude(reply))
    result = await suites.run_agent(suite)
    checks = await suites.grade(suite, result, recheck_failures=False)
    _print(checks)
    assert [c.check_id for c in checks if c.passed] == []
