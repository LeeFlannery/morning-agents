# Adding an Agent

An agent is a Python class. The MCP server it calls can be written in any language that speaks MCP over stdio; the two in `mcp-servers/` are TypeScript, and each tool returns JSON text. This page assumes your server exists at `mcp-servers/some-mcp/index.ts`.

## Step 1: Write the agent

Create `morning_agents/agents/my_agent.py`:

```python
from __future__ import annotations

import json
from datetime import datetime, timezone

import anthropic
from mcp import ClientSession

from morning_agents.agents.base import BaseAgent
from morning_agents.config import HAIKU
from morning_agents.contracts.models import AgentResult, AgentStatus, Finding, Severity, ToolCall
from morning_agents.skills.mcp_utils import call_tool, extract_json, parse_failure_message, parse_tool_result
from morning_agents.skills.timing import elapsed_ms, ms_timer

_client = anthropic.AsyncAnthropic()


class MyAgent(BaseAgent):
    name = "my_agent"
    display_name = "🔥 My Agent"
    mcp_servers = ["some-mcp"]          # must match SERVER_REGISTRY keys
    depends_on = []                     # optional: list of agent names to wait for
    model = HAIKU                       # optional: defaults to MODEL (Sonnet)

    def get_system_prompt(self) -> str:
        return (
            "You are a specialist. "
            "Always respond with valid JSON matching this shape:\n"
            '{"findings": [{"title": str, "detail": str, "severity": "info"|"warning"|"action_needed"}]}'
        )

    async def run(self, sessions: dict[str, ClientSession], upstream: dict | None = None) -> AgentResult:
        started_at = datetime.now(tz=timezone.utc)
        session = sessions["some-mcp"]
        tool_calls: list[ToolCall] = []
        findings: list[Finding] = []

        # 1. Call MCP tools
        with ms_timer() as elapsed:
            result = await call_tool(session, "some_tool", {})
        tool_calls.append(ToolCall(tool="some_tool", server="some-mcp", duration_ms=elapsed[0], success=True))

        data = parse_tool_result(result)

        # 2. Feed to Claude
        with ms_timer() as elapsed:
            response = await _client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=self.get_system_prompt(),
                messages=[{"role": "user", "content": json.dumps(data)}],
            )
        tool_calls.append(ToolCall(tool="messages.create", server="anthropic", duration_ms=elapsed[0], success=True))

        # 3. Parse findings. extract_json ignores code fences and any text
        #    the model adds before or after the JSON.
        try:
            parsed = extract_json(response.content[0].text)
        except json.JSONDecodeError:
            completed_at = datetime.now(tz=timezone.utc)
            return AgentResult(
                agent_name=self.name,
                agent_display_name=self.display_name,
                status=AgentStatus.error,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=elapsed_ms(started_at, completed_at),
                tool_calls=tool_calls,
                error=parse_failure_message(response),
            )

        now = datetime.now(tz=timezone.utc)

        for i, item in enumerate(parsed.get("findings", []), start=1):
            findings.append(Finding(
                id=f"my_agent-{i:03d}",
                source_agent=self.name,
                category="some_category",
                severity=Severity(item.get("severity", "info")),
                title=item.get("title", "?"),
                detail=item.get("detail", ""),
                metadata={"tool_id": "my_tool_id"},   # always include tool_id
                timestamp=now,
            ))

        if not findings:
            findings.append(Finding(
                id="my_agent-000",
                source_agent=self.name,
                category="all_clear",
                severity=Severity.info,
                title="Everything looks good",
                detail="No issues found.",
                metadata={"tool_id": "my_tool_id"},
                timestamp=now,
            ))

        completed_at = datetime.now(tz=timezone.utc)
        return AgentResult(
            agent_name=self.name,
            agent_display_name=self.display_name,
            status=AgentStatus.success,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=elapsed_ms(started_at, completed_at),
            findings=findings,
            tool_calls=tool_calls,
        )
```

## Step 2: Register the MCP server

In `morning_agents/config.py`, define the server and add it to `SERVER_REGISTRY`. The path is relative to the repo folder, like the existing ones:

```python
SOME_MCP = StdioServerParameters(
    command="bun",
    args=["run", "mcp-servers/some-mcp/index.ts"],
)

SERVER_REGISTRY = {
    # ... existing entries ...
    "some-mcp": SOME_MCP,
}
```

## Step 3: Register the agent in the CLI

In `morning_agents/cli.py`:

```python
from morning_agents.agents.my_agent import MyAgent

_AGENTS = {
    "brewmaster": BrewmasterAgent,
    "devenv": DevEnvAgent,
    "pr_queue": PRQueueAgent,
    "cross_ref": CrossRefAgent,
    "my_agent": MyAgent,    # add this
}
```

`_AGENTS` only makes the name valid for `--agent my_agent`. To run it in the default briefing, also add it to the default list on the `--agent` option in `main()`, in the same file:

```python
agent: list[str] = typer.Option(
    ["brewmaster", "devenv", "pr_queue", "cross_ref", "my_agent"],
    "--agent", "-a",
    ...
)
```

## Step 4: Set `tool_id`

Cross-reference rules find findings by the `tool_id` in `Finding.metadata`. Pick a stable, lowercase identifier and put it on every finding your agent emits.

```python
metadata={"tool_id": "my_tool_id", ...}
```

Rules only see agents that Cross-Reference depends on. To include yours, add its name to `depends_on` in `morning_agents/agents/cross_ref.py`.

## Step 5: Write evals

Give the agent a golden eval, so every pull request checks its output. [Evals](evals.md) explains how they work.

**1. Freeze the tool output.** Save what each MCP tool returns as JSON in `evals/golden/my_agent/`. The file layout is up to your test, which loads the files and hands `MockMCPSession` a dict of tool name to output. Brewmaster's fixtures use one file per tool:

```json
{
  "tool": "some_tool",
  "output": { "items": [{ "name": "widget", "current": "1.0.0", "latest": "2.0.0" }] }
}
```

**2. Write the criteria** in `evals/golden/my_agent/criteria.yaml`:

```yaml
agent: my_agent
description: "My Agent flags major upgrades"

checks:
  - id: "widget-major"
    description: "widget 1.0.0 → 2.0.0 is a major upgrade and should be action_needed"
    expected:
      finding_mentions: ["widget"]
      severity: "action_needed"
```

**3. Add the test** as `evals/test_golden_my_agent.py`. Copy `evals/test_golden_brewmaster.py` and change the agent, the fixture files and the session name. The file name matters: `evals/conftest.py` marks every `test_golden_*.py` as a golden eval, and CI runs those in the `golden-evals` check.

```bash
uv run --env-file .env pytest evals/test_golden_my_agent.py -s
```

Tests that need no keys go in any other `evals/test_*.py` file and run in the `tests` check:

```bash
uv run pytest -m "not golden and not live"
```

If you add a test that talks to a real MCP server, add its file name to `LIVE_FILES` in `evals/conftest.py` so CI skips it.

`morning-agents eval` has its own list of suites in `_run_eval()` in `cli.py`. Add yours there if you want that command to run it.
