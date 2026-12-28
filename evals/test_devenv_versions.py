"""DevEnv must take versions from its tools, not from the model. No API calls."""
from __future__ import annotations

import pytest

from evals.mocks import FakeClaude, MockMCPSession
from morning_agents.config import user_path
from morning_agents.skills.mcp_utils import ToolError


@pytest.fixture
def devenv(monkeypatch: pytest.MonkeyPatch):
    # The agent module builds an API client on import, which needs a key to exist.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    from morning_agents.agents import devenv as module

    return module


async def _node_finding(devenv, monkeypatch, node_tool: dict, claude_item: dict):
    fixtures = {
        "check_xcode_version": {"installed": "27.3", "latest": "27.3", "cli_tools_installed": True},
        "check_vscode_version": {"installed": "1.147.0", "latest": "1.151.1"},
        "check_node_version": node_tool,
        "check_python_version": {"installed": "3.15.3", "latest": "3.15.3"},
    }
    monkeypatch.setattr(devenv, "_client", FakeClaude({"findings": [{"tool": "Node.js", "tool_id": "node", **claude_item}]}))
    result = await devenv.DevEnvAgent().run({"devenv-mcp": MockMCPSession(fixtures)})
    assert result.status.value == "success"
    assert [f.metadata["tool_id"] for f in result.findings] == ["xcode", "vscode", "node", "python"]
    return result.findings[2]


async def test_unknown_latest_is_not_called_a_patch(devenv, monkeypatch) -> None:
    finding = await _node_finding(
        devenv, monkeypatch,
        {"installed": "26.14.0", "latest_lts": "unknown"},
        {"installed": "26.14.0", "jump": "patch", "detail": "1 patch behind LTS."},
    )
    assert finding.title == "Node.js: 26.14.0 → unknown (unknown)"
    assert finding.metadata["version_jump"] == "unknown"
    assert finding.category == "version_unknown"
    assert finding.severity.value == "warning"


async def test_a_tool_that_is_not_installed_is_a_warning(devenv, monkeypatch) -> None:
    finding = await _node_finding(devenv, monkeypatch, {"installed": "not_installed", "latest_lts": "26.15.1"}, {})
    assert finding.title == "Node.js: not installed"
    assert (finding.category, finding.severity.value) == ("not_installed", "warning")


async def test_model_cannot_misquote_the_latest_version(devenv, monkeypatch) -> None:
    finding = await _node_finding(
        devenv, monkeypatch,
        {"installed": "20.11.0", "latest_lts": "22.14.0"},
        {"installed": "20.11.0", "latest": "20.11.1", "jump": "patch", "detail": "Small update."},
    )
    assert finding.title == "Node.js: 20.11.0 → 22.14.0 (major)"
    assert finding.severity.value == "action_needed"


async def test_installed_ahead_of_lts_is_current(devenv, monkeypatch) -> None:
    finding = await _node_finding(
        devenv, monkeypatch,
        {"installed": "26.14.0", "latest_lts": "24.20.0"},
        {"installed": "26.14.0", "latest": "24.20.0", "jump": "minor", "detail": "Ahead of LTS."},
    )
    assert finding.metadata["version_jump"] == "current"
    assert finding.severity.value == "info"


async def test_one_failed_check_does_not_hide_the_others(devenv, monkeypatch) -> None:
    # check_vscode_version is missing, so the mock session answers it with an error.
    fixtures = {
        "check_xcode_version": {"installed": "27.3", "latest": "27.3", "cli_tools_installed": True},
        "check_node_version": {"installed": "26.14.0", "latest_lts": "26.15.1"},
        "check_python_version": {"installed": "3.15.3", "latest": "3.15.3"},
    }
    monkeypatch.setattr(devenv, "_client", FakeClaude({"findings": []}))
    result = await devenv.DevEnvAgent().run({"devenv-mcp": MockMCPSession(fixtures)})
    assert result.status.value == "success"
    vscode = result.findings[1]
    assert vscode.title == "VS Code: unknown → unknown (unknown)"
    assert "Unknown tool: check_vscode_version" in vscode.detail
    assert [f.metadata["version_jump"] for f in result.findings] == ["current", "unknown", "minor", "current"]
    assert {c.tool: c.success for c in result.tool_calls}["check_vscode_version"] is False


async def test_every_check_failing_is_an_error(devenv, monkeypatch) -> None:
    monkeypatch.setattr(devenv, "_client", FakeClaude({"findings": []}))
    with pytest.raises(ToolError, match="every check failed"):  # the orchestrator reports it
        await devenv.DevEnvAgent().run({"devenv-mcp": MockMCPSession({})})


def test_servers_get_the_users_path_without_this_projects_python() -> None:
    """`uv run` puts .venv/bin first, which would hide the user's own python3."""
    assert user_path("/repo/.venv/bin:/Users/me/.nvm/bin:/usr/bin", "/repo/.venv") == "/Users/me/.nvm/bin:/usr/bin"
