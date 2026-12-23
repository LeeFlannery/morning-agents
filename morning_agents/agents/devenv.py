from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import anthropic
from mcp import ClientSession

from morning_agents.agents.base import BaseAgent
from morning_agents.config import HAIKU
from morning_agents.contracts.models import (
    AgentResult,
    AgentStatus,
    Finding,
    Severity,
    ToolCall,
)
from morning_agents.skills.mcp_utils import call_tool, extract_json, parse_failure_message, parse_tool_result, strip_fences
from morning_agents.skills.semver import classify
from morning_agents.skills.severity import from_version_jump
from morning_agents.skills.timing import elapsed_ms, ms_timer

_client = anthropic.AsyncAnthropic()

_TOOL_ID_MAP = {
    "check_xcode_version": "xcode",
    "check_vscode_version": "vscode",
    "check_node_version": "node",
    "check_python_version": "python",
}


class DevEnvAgent(BaseAgent):
    name = "devenv"
    display_name = "🛠️  DevEnv"
    mcp_servers = ["devenv-mcp"]
    model = HAIKU

    def get_system_prompt(self) -> str:
        return (
            "You are a macOS development environment specialist. "
            "Your job is to check installed dev tool versions against latest available versions. "
            "For each tool: classify the version jump (patch/minor/major/current/unknown), "
            "assess impact, and recommend action if an update is needed. "
            "Be concise and specific. "
            'When a tool already has a "jump" field, it was computed from the versions: '
            "use that value and keep your detail consistent with it. "
            "Always respond with valid JSON matching this shape:\n"
            '{"findings": [{"tool": str, "tool_id": str, "installed": str, "latest": str, '
            '"jump": "patch"|"minor"|"major"|"current"|"unknown"|"not_installed", '
            '"detail": str}]}'
        )

    async def run(self, sessions: dict[str, ClientSession], upstream: dict | None = None) -> AgentResult:
        started_at = datetime.now(tz=timezone.utc)
        session = sessions["devenv-mcp"]
        tool_calls: list[ToolCall] = []
        findings: list[Finding] = []

        # ── Step 1: fetch all version checks concurrently ─────────────────────
        with ms_timer() as elapsed:
            xcode_result, vscode_result, node_result, python_result = await asyncio.gather(
                call_tool(session, "check_xcode_version", {}),
                call_tool(session, "check_vscode_version", {}),
                call_tool(session, "check_node_version", {}),
                call_tool(session, "check_python_version", {}),
            )
        for tool_name in ("check_xcode_version", "check_vscode_version", "check_node_version", "check_python_version"):
            tool_calls.append(ToolCall(tool=tool_name, server="devenv-mcp", duration_ms=elapsed[0], success=True))

        xcode = parse_tool_result(xcode_result)
        vscode = parse_tool_result(vscode_result)
        node = parse_tool_result(node_result)
        python = parse_tool_result(python_result)

        # ── Step 2: Claude reasoning ──────────────────────────────────────────
        def _for_claude(tool_id: str, data: dict, latest_key: str = "latest") -> dict:
            entry = {**data, "tool_id": tool_id}
            jump = classify(str(data.get("installed", "")), str(data.get(latest_key, "")))
            if jump != "unknown":
                entry["jump"] = jump
            return entry

        user_content = "Dev tool versions:\n" + json.dumps({
            "xcode": _for_claude("xcode", xcode),
            "vscode": _for_claude("vscode", vscode),
            "node": _for_claude("node", node, "latest_lts"),
            "python": _for_claude("python", python),
        }, indent=2)

        with ms_timer() as elapsed:
            response = await _client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=self.get_system_prompt(),
                messages=[{"role": "user", "content": user_content}],
            )
        tool_calls.append(ToolCall(tool="messages.create", server="anthropic", duration_ms=elapsed[0], success=True))

        # ── Step 3: parse Claude response into Findings ───────────────────────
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

        # Versions as the tools reported them. These win over Claude's echo.
        reported = {
            "xcode": (xcode.get("installed"), xcode.get("latest")),
            "vscode": (vscode.get("installed"), vscode.get("latest")),
            "node": (node.get("installed"), node.get("latest_lts")),
            "python": (python.get("installed"), python.get("latest")),
        }

        for i, item in enumerate(parsed.get("findings", []), start=1):
            tool_name = item.get("tool", "?")
            installed = item.get("installed", "?")
            latest = item.get("latest", "?")
            jump = item.get("jump", "unknown")
            tool_id = item.get("tool_id") or _TOOL_ID_MAP.get(item.get("tool", ""), "unknown")

            if tool_id in reported:
                tool_installed, tool_latest = reported[tool_id]
                installed = str(tool_installed) if tool_installed else installed
                latest = str(tool_latest) if tool_latest else "unknown"

            if installed == "not_installed":
                severity = Severity.warning
                category = "not_installed"
            elif latest in ("unknown", "?", ""):
                # No latest version to compare with, so don't claim a jump.
                latest = "unknown"
                jump = "unknown"
                severity = from_version_jump(jump)
                category = "version_unknown"
            else:
                # Local semver is authoritative; Claude's jump is the fallback
                local = classify(installed, latest)
                if local != "unknown":
                    jump = local
                severity = from_version_jump(jump)
                category = "safe_upgrade" if severity == Severity.info else "outdated_tool"

            findings.append(Finding(
                id=f"devenv-{i:03d}",
                source_agent=self.name,
                category=category,
                severity=severity,
                title=f"{tool_name}: {installed} → {latest} ({jump})" if installed != "not_installed" else f"{tool_name}: not installed",
                detail=item.get("detail", ""),
                metadata={
                    "tool_id": tool_id,
                    "tool": tool_name,
                    "installed_version": installed,
                    "latest_version": latest,
                    "version_jump": jump,
                    "source": "devenv",
                },
                timestamp=now,
            ))

        if not findings:
            findings.append(Finding(
                id="devenv-000",
                source_agent=self.name,
                category="all_clear",
                severity=Severity.info,
                title="Dev environment is up to date",
                detail="All checked tools are current.",
                metadata={"tool_id": "devenv"},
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
