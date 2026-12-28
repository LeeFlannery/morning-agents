"""PR Queue reports an error, not an all-clear, when GitHub search fails, and ranks what it finds. No API calls."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from evals.mocks import ByArguments, FakeClaude, MockMCPSession
from morning_agents.orchestrator import Orchestrator
from morning_agents.orchestrator.server_manager import ServerManager


@pytest.fixture
def pr_queue(monkeypatch: pytest.MonkeyPatch):
    # The agent module builds an API client on import, which needs a key to exist.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    from morning_agents.agents import pr_queue as module

    monkeypatch.setattr(module, "GITHUB_USERNAME", "lee")
    return module


def _result(text: str, is_error: bool = False) -> SimpleNamespace:
    return SimpleNamespace(content=[SimpleNamespace(text=text)], isError=is_error)


class FakeSession:
    def __init__(self, result: SimpleNamespace, tools: tuple[str, ...] = ("search_pull_requests",)) -> None:
        self._result = result
        self._tools = tools

    async def list_tools(self) -> SimpleNamespace:
        return SimpleNamespace(tools=[SimpleNamespace(name=n) for n in self._tools])

    async def call_tool(self, tool_name: str, arguments: dict | None = None) -> SimpleNamespace:
        return self._result


@pytest.mark.parametrize(
    "result",
    [
        _result("failed to search pull requests: 401 Bad credentials", is_error=True),
        _result("401 Bad credentials"),
        _result(json.dumps({"message": "Bad credentials", "status": "401"})),
    ],
)
async def test_rejected_token_is_an_error_not_an_all_clear(pr_queue, result) -> None:
    agent_result = await pr_queue.PRQueueAgent().run({"github-mcp": FakeSession(result)})
    assert agent_result.status.value == "error"
    assert "GitHub search failed" in agent_result.error
    assert "Bad credentials" in agent_result.error
    assert agent_result.findings == []
    assert all(not call.success for call in agent_result.tool_calls)


async def test_missing_search_tool_is_an_error(pr_queue) -> None:
    session = FakeSession(_result("[]"), tools=("list_notifications",))
    agent_result = await pr_queue.PRQueueAgent().run({"github-mcp": session})
    assert agent_result.status.value == "error"
    assert "search_pull_requests" in agent_result.error


async def test_empty_search_is_still_an_all_clear(pr_queue) -> None:
    session = FakeSession(_result(json.dumps({"total_count": 0, "items": []})))
    agent_result = await pr_queue.PRQueueAgent().run({"github-mcp": session})
    assert agent_result.status.value == "success"
    assert [f.category for f in agent_result.findings] == ["all_clear"]


def test_parse_accepts_a_bare_list(pr_queue) -> None:
    assert pr_queue.parse_search_result(_result('[{"number": 1}]')) == ([{"number": 1}], 1)


# The exact reply github-mcp-server gives when a search matches nothing.
NO_MATCH = '{"total_count":0,"incomplete_results":false,"search_type":"lexical"}'


async def test_real_no_match_response_is_an_all_clear(pr_queue) -> None:
    agent_result = await pr_queue.PRQueueAgent().run({"github-mcp": FakeSession(_result(NO_MATCH))})
    assert agent_result.status.value == "success"
    assert [f.category for f in agent_result.findings] == ["all_clear"]


def test_missing_items_with_a_nonzero_count_is_an_error(pr_queue) -> None:
    broken = '{"total_count":3,"incomplete_results":false,"search_type":"lexical"}'
    with pytest.raises(pr_queue.GitHubSearchError):
        pr_queue.parse_search_result(_result(broken))


@pytest.mark.parametrize("missing", ["GITHUB_TOKEN", "GITHUB_USERNAME"])
async def test_a_missing_variable_is_named_and_starts_no_server(pr_queue, monkeypatch, missing) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "test-token-not-used")
    monkeypatch.setenv("GITHUB_USERNAME", "lee")
    monkeypatch.delenv(missing)
    started: set[str] = set()

    async def start_servers(self, needed: set[str]) -> None:
        started.update(needed)

    monkeypatch.setattr(ServerManager, "start_servers", start_servers)
    briefing = await Orchestrator([pr_queue.PRQueueAgent], persist=False).run()
    [result] = briefing.agent_results
    assert (result.status.value, result.error) == ("error", f"{missing} not set")
    assert started == set()


def _pr(number: int, repo: str = "lee/v0-page") -> dict:
    """Shaped like a real search result, which has a long internal id besides its number."""
    return {
        "id": 7315879166 + number, "number": number, "title": f"PR {number}", "body": "SECRET BODY",
        "html_url": f"https://github.com/{repo}/pull/{number}", "user": {"login": "lee", "id": 99887766},
        "created_at": "2026-03-24T15:00:00Z", "labels": [{"name": "bug", "id": 5544332211}],
    }


async def test_claude_sees_one_way_to_name_a_pr(pr_queue, monkeypatch) -> None:
    claude = FakeClaude({"findings": [{"pr": "lee/v0-page#36", "severity": "warning", "detail": "Ready to merge."}]})
    monkeypatch.setattr(pr_queue, "_client", claude)
    session = FakeSession(_result(json.dumps({"total_count": 1, "items": [{**_pr(36), "draft": True}]})))
    [finding] = (await pr_queue.PRQueueAgent().run({"github-mcp": session})).findings
    assert finding.detail == "Ready to merge."
    assert finding.metadata["url"] == "https://github.com/lee/v0-page/pull/36"
    assert '"draft": true' in claude.prompts[0]
    assert '"pr": "lee/v0-page#36"' in claude.prompts[0]
    for noise in ("7315879202", "99887766", "5544332211", "SECRET BODY"):
        assert noise not in claude.prompts[0]


async def test_prs_past_the_first_page_are_mentioned(pr_queue, monkeypatch) -> None:
    monkeypatch.setattr(pr_queue, "_client", FakeClaude({"findings": []}))
    session = FakeSession(_result(json.dumps({"total_count": 34, "items": [_pr(n) for n in range(1, 21)]})))
    findings = (await pr_queue.PRQueueAgent().run({"github-mcp": session})).findings
    more = [f for f in findings if f.category == "not_shown"]
    assert [f.title for f in more] == ["14 more PRs awaiting your review", "14 more open PRs of yours"]


@pytest.mark.parametrize(
    "search, priority, severity",
    [
        ("review-requested:", "action", "action_needed"),
        ("review-requested:", "info", "info"),
        ("review-requested:", "huh", "warning"),
        ("author:", "warning", "warning"),
        ("author:", "huh", "info"),
    ],
)
async def test_claudes_priority_sets_the_severity(pr_queue, monkeypatch, search, priority, severity) -> None:
    """An unknown priority falls back to a warning for a review and info for your own PR."""
    reply = {"findings": [{"pr": "lee/v0-page#36", "severity": priority, "detail": "x"}]}
    monkeypatch.setattr(pr_queue, "_client", FakeClaude(reply))
    found = {"review-requested:": [], "author:": [], search: [_pr(36)]}
    session = MockMCPSession({"search_pull_requests": ByArguments(found)})
    [finding] = (await pr_queue.PRQueueAgent().run({"github-mcp": session})).findings
    assert finding.severity.value == severity
