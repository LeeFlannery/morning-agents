"""What the agents' own code decides, checked on the golden fixtures. No API calls.

Each agent runs on a Claude reply that says nothing. Every fact below has to
hold anyway, because none of it may depend on Claude. The suites themselves must
notice that Claude said nothing.
"""
from __future__ import annotations

import json

import pytest

from evals import suites
from evals.coverage import missing_packages
from evals.judge import CheckResult
from evals.mocks import ByArguments, FakeClaude, load_upstream_fixture
from morning_agents.agents import brewmaster, devenv, pr_queue
from morning_agents.agents.cross_ref import CrossRefAgent
from morning_agents.contracts.models import AgentResult

SILENT = {"findings": []}
MODULES = {"brewmaster": brewmaster, "devenv": devenv, "pr_queue": pr_queue}


async def _run(monkeypatch, suite, reply=SILENT) -> tuple[AgentResult, FakeClaude]:
    claude = FakeClaude(reply)
    monkeypatch.setattr(MODULES[suite.agent], "_client", claude)
    result = await suites.run_agent(suite)
    assert result.status.value == "success", result.error
    return result, claude


def _facts(result: AgentResult) -> dict[str, tuple[str, str]]:
    return {
        f.metadata["tool_id"]: (f.metadata["version_jump"], f.severity.value)
        for f in result.findings
        if "version_jump" in f.metadata
    }


async def test_brewmaster_facts(monkeypatch) -> None:
    result, _ = await _run(monkeypatch, suites.BREWMASTER)
    assert _facts(result) == {
        "node": ("major", "action_needed"),
        "python@3.11": ("patch", "info"),
        "git": ("patch", "info"),
        "wget": ("minor", "warning"),
        "jq": ("patch", "info"),
        "visual-studio-code": ("minor", "warning"),
    }
    assert [f.title for f in result.findings if f.category == "doctor_warning"] == [
        "brew doctor: /usr/local/include/node is not writable.",
        "brew doctor: Some installed formulae are deprecated or disabled.",
        "brew doctor: You have unlinked kegs in your Cellar.",
    ]


async def test_doctor_advice_stays_with_its_warning(monkeypatch) -> None:
    """Claude once answered in its own order, and three of five warnings got another's advice."""
    reply = {"doctor_warnings": [{"id": 3, "detail": "link it"}, {"id": "1", "detail": "chown it"}, {"id": 9, "detail": "?"}]}
    result, claude = await _run(monkeypatch, suites.BREWMASTER, reply)
    node, deprecated, unlinked = [f.detail for f in result.findings if f.category == "doctor_warning"]
    assert (node, unlinked) == ("chown it", "link it")
    assert "openssl@3.0" in deprecated  # no advice, so brew's own text
    assert '"id": 3' in claude.prompts[0]


async def test_an_invented_doctor_warning_cannot_replace_the_real_one(monkeypatch) -> None:
    result, _ = await _run(monkeypatch, suites.BREWMASTER, {"doctor_warnings": [{"id": 1, "detail": "Your cache is large."}]})
    doctor = [f for f in result.findings if f.category == "doctor_warning"]
    assert "/usr/local/include/node is not writable" in doctor[0].title
    assert len(doctor) == 3


async def test_brewmaster_long_list_facts(monkeypatch) -> None:
    result, _ = await _run(monkeypatch, suites.BREWMASTER_LONG)
    assert missing_packages(suites.BREWMASTER_LONG.fixtures["list_outdated"], result) == []
    facts = _facts(result)
    # Start, middle and end of the list.
    assert facts["node"] == ("major", "action_needed")
    assert facts["imagemagick"] == ("patch", "info")
    assert facts["gh"] == ("minor", "warning")
    assert facts["raycast"] == ("patch", "info")
    assert any(f.category == "doctor_warning" for f in result.findings)


async def test_devenv_reports_every_tool_when_claude_is_silent(monkeypatch) -> None:
    result, _ = await _run(monkeypatch, suites.DEVENV)
    assert _facts(result) == {
        "xcode": ("major", "action_needed"),
        "vscode": ("minor", "warning"),
        "node": ("major", "action_needed"),
        "python": ("minor", "warning"),
    }


async def test_pr_queue_reports_every_pr_when_claude_is_silent(monkeypatch) -> None:
    result, _ = await _run(monkeypatch, suites.PR_QUEUE)
    # Two repos have a #45. One is yours, one is waiting for you.
    assert {(f.metadata["repo"], f.metadata["pr_id"]): f.category for f in result.findings} == {
        ("LeeFlannery/morning-agents", "312"): "pr_review",
        ("LeeFlannery/hushcut", "298"): "pr_review",
        ("LeeFlannery/hushcut", "45"): "pr_review",
        ("LeeFlannery/morning-agents", "45"): "pr_update",
        ("LeeFlannery/morning-agents", "101"): "pr_update",
    }
    assert len(suites.without_detail(result)) == 5


async def test_pr_queue_prompt_keeps_yours_and_theirs_apart(monkeypatch) -> None:
    _, claude = await _run(monkeypatch, suites.PR_QUEUE)
    [prompt] = claude.prompts
    to_review, own = prompt.split("The user's own open PRs (2):")
    assert "awaiting the user's review (3):" in to_review
    assert "hushcut/pull/45" in to_review and "morning-agents/pull/45" not in to_review
    assert "morning-agents/pull/45" in own and "hushcut/pull/45" not in own


async def test_pr_queue_does_not_ask_about_data_it_never_fetched(monkeypatch) -> None:
    _, claude = await _run(monkeypatch, suites.PR_QUEUE)
    [system] = claude.systems
    assert "failing CI" not in system and "CI failures" not in system
    assert "not given CI results" in system


async def test_frozen_prs_keep_their_age(monkeypatch) -> None:
    """The fixtures were captured in March. A 5 day old PR must not read as months old."""
    _, claude = await _run(monkeypatch, suites.PR_QUEUE)
    assert '"created_at_relative": "5 days ago"' in claude.prompts[0]


async def test_pr_queue_matches_claudes_findings_by_repo_and_number(monkeypatch) -> None:
    reply = {"findings": [
        {"pr": "hushcut#45", "severity": "action", "detail": "theirs"},
        {"pr": "leeflannery/morning-agents#45", "severity": "info", "detail": "mine"},
        {"pr": "LeeFlannery/hushcut#999", "severity": "action", "detail": "made up"},
    ]}
    result, _ = await _run(monkeypatch, suites.PR_QUEUE, reply)
    details = {(f.metadata["repo"], f.metadata["pr_id"]): (f.detail, f.severity.value) for f in result.findings}
    assert details["LeeFlannery/hushcut", "45"] == ("theirs", "action_needed")
    assert details["LeeFlannery/morning-agents", "45"] == ("mine", "info")
    assert len(details) == 5


async def test_brewmaster_all_clear_needs_a_healthy_doctor(monkeypatch) -> None:
    async def titles(doctor: dict) -> list[str]:
        fixtures = {"list_outdated": {"formulae": [], "casks": []}, "get_doctor_status": doctor}
        monkeypatch.setattr(brewmaster, "_client", FakeClaude({"doctor_warnings": [{"id": 1, "detail": "Invented."}]}))
        result = await brewmaster.BrewmasterAgent().run({"homebrew-mcp": suites.MockMCPSession(fixtures)})
        return [f.title for f in result.findings]

    assert await titles({"healthy": True, "warnings": []}) == ["Homebrew is up to date"]
    [unhealthy] = await titles({"healthy": False, "warnings": []})
    assert "did not report a healthy system" in unhealthy


async def test_cross_reference_links_the_node_upgrade_to_its_pr() -> None:
    upstream = load_upstream_fixture(str(suites.GOLDEN / "cross_ref/upstream_results.json"))
    result = await CrossRefAgent().run({}, upstream)
    [finding] = result.findings
    assert finding.category == "cross_reference"
    assert finding.severity.value == "warning"
    assert set(finding.metadata["source_findings"]) == {"brew-001", "devenv-001", "pr-001"}


def test_a_changed_query_fails_loudly() -> None:
    frozen = ByArguments({"review-requested:": 1, "author:": 2})
    assert frozen.pick({"query": "is:pr author:lee"}) == 2
    with pytest.raises(AssertionError, match="0 frozen outputs"):
        frozen.pick({"query": "is:pr involves:lee"})


@pytest.mark.parametrize("suite", suites.JUDGED, ids=lambda s: s.folder)
def test_criteria_are_readable(suite) -> None:
    ids = [c["id"] for c in suite.criteria["checks"]]
    assert ids and len(ids) == len(set(ids))
    assert all(c["description"] for c in suite.criteria["checks"])
    json.dumps(suite.criteria)


@pytest.mark.parametrize("suite", suites.ALL, ids=lambda s: s.folder)
async def test_a_suite_fails_when_claude_writes_nothing(monkeypatch, suite) -> None:
    async def approve_everything(**_kwargs) -> list[CheckResult]:
        return []

    monkeypatch.setattr(suites, "judge_agent_output", approve_everything)
    monkeypatch.setattr(MODULES[suite.agent], "_client", FakeClaude(SILENT))
    assert [c.check_id for c in await suites.check_suite(suite) if not c.passed] == ["every-finding-has-detail"]
