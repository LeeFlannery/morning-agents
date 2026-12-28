from __future__ import annotations

import os
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from mcp import ClientSession

from morning_agents.config import MODEL
from morning_agents.contracts.models import AgentResult, AgentStatus, ToolCall
from morning_agents.skills.timing import elapsed_ms

if TYPE_CHECKING:
    from morning_agents.orchestrator.resources import ResourceContext


class BaseAgent(ABC):
    name: str
    display_name: str
    mcp_servers: list[str]
    depends_on: list[str] = []
    required_env: list[str] = []  # the agent is not run, nor its servers started, without these
    workspace_type: Literal["none", "scratch", "persistent"] = "none"
    model: str = MODEL

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        for attr in ("name", "display_name", "mcp_servers"):
            if not hasattr(cls, attr):
                raise TypeError(f"{cls.__name__} must define class attribute '{attr}'")

    def __init__(self, resources: "ResourceContext | None" = None) -> None:
        self._resources = resources

    @abstractmethod
    async def run(
        self,
        sessions: dict[str, ClientSession],
        upstream: dict[str, AgentResult] | None = None,
    ) -> AgentResult:
        """Execute the agent. Receives connected MCP sessions and optional upstream results."""
        ...

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt for this agent's Claude API call."""
        ...

    def missing_env(self) -> list[str]:
        """The environment variables this agent needs that are not set."""
        return [name for name in self.required_env if not os.environ.get(name)]

    def _error(self, started_at: datetime, tool_calls: list[ToolCall], message: str) -> AgentResult:
        completed_at = datetime.now(tz=timezone.utc)
        return AgentResult(
            agent_name=self.name,
            agent_display_name=self.display_name,
            status=AgentStatus.error,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=elapsed_ms(started_at, completed_at),
            tool_calls=tool_calls,
            error=message,
        )

    @property
    def workspace(self) -> Path | None:
        """Returns the agent's isolated workspace directory, or None if not configured."""
        if self.workspace_type == "none" or self._resources is None:
            return None
        return self._resources.get_workspace(self.name)
