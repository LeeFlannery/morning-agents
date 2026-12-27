"""PR Queue must report an error, not an all-clear, when GitHub search fails. No API calls."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest


@pytest.fixture
def pr_queue(monkeypatch: pytest.MonkeyPatch):
    # The agent module builds an API client on import, which needs a key to exist.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    from morning_agents.agents import pr_queue as module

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
    assert pr_queue.parse_search_result(_result('[{"number": 1}]')) == [{"number": 1}]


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
