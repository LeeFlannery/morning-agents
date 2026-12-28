from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from morning_agents.agents.base import BaseAgent
from morning_agents.contracts.models import AgentResult, AgentStatus


@dataclass
class MockToolContent:
    text: str


@dataclass
class MockToolResult:
    content: list[MockToolContent]
    isError: bool = False


@dataclass
class MockTool:
    name: str


@dataclass
class MockListToolsResult:
    tools: list[MockTool]


@dataclass
class ByArguments:
    """Frozen outputs of a tool that is called more than once in a run.

    Keys are text to look for in the call's arguments. Exactly one must match,
    so a changed query fails loudly and never gets the wrong data.
    """

    outputs: dict[str, Any] = field(default_factory=dict)

    def pick(self, arguments: dict) -> Any:
        text = json.dumps(arguments)
        matches = [output for key, output in self.outputs.items() if key in text]
        if len(matches) != 1:
            raise AssertionError(f"{len(matches)} frozen outputs match the arguments {text}")
        return matches[0]


class FakeClaude:
    """Stands in for an agent module's `_client`. Always gives the same reply and records each prompt."""

    def __init__(self, reply: Any) -> None:
        self.prompts: list[str] = []
        self.systems: list[str] = []
        message = SimpleNamespace(
            content=[SimpleNamespace(type="text", text=json.dumps(reply))], stop_reason="end_turn"
        )

        async def create(**kwargs: Any) -> SimpleNamespace:
            self.prompts.append(kwargs["messages"][0]["content"])
            self.systems.append(kwargs["system"])
            return message

        self.messages = SimpleNamespace(create=create)


class StubAgent(BaseAgent):
    """An agent that finds nothing. Subclass it to change its name, status or `run`."""

    name = "stub"
    display_name = "Stub"
    mcp_servers: list[str] = []
    status = AgentStatus.success
    error: str | None = None

    def get_system_prompt(self) -> str:
        return ""

    async def run(self, sessions, upstream=None) -> AgentResult:
        now = datetime.now(timezone.utc)
        return AgentResult(
            agent_name=self.name, agent_display_name=self.display_name, status=self.status,
            started_at=now, completed_at=now, duration_ms=0, error=self.error,
        )


class MockMCPSession:
    """Returns frozen tool outputs for golden test cases.

    fixtures: { tool_name: raw_output_dict }
    Each call_tool invocation JSON-encodes the fixture and wraps it in MockToolResult.
    """

    def __init__(self, fixtures: dict[str, Any]) -> None:
        self.fixtures = fixtures
        self.calls: list[tuple[str, dict]] = []

    async def call_tool(self, tool_name: str, arguments: dict | None = None) -> MockToolResult:
        self.calls.append((tool_name, arguments or {}))
        if tool_name not in self.fixtures:
            return MockToolResult(
                content=[MockToolContent(text=json.dumps({"error": f"Unknown tool: {tool_name}"}))],
                isError=True,
            )
        output = self.fixtures[tool_name]
        if isinstance(output, ByArguments):
            output = output.pick(arguments or {})
        return MockToolResult(content=[MockToolContent(text=json.dumps(output))])

    async def list_tools(self) -> MockListToolsResult:
        return MockListToolsResult(tools=[MockTool(name=name) for name in self.fixtures])


def load_upstream_fixture(filepath: str) -> dict[str, AgentResult]:
    """Load frozen upstream AgentResult objects from a JSON fixture file."""
    with open(filepath) as f:
        data = json.load(f)

    return {
        agent_name: AgentResult.model_validate(raw)
        for agent_name, raw in data["upstream"].items()
    }
