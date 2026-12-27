from __future__ import annotations

import asyncio
import json
import logging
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
from morning_agents.skills.mcp_utils import call_tool, extract_json, parse_failure_message, parse_tool_result
from morning_agents.skills.semver import classify
from morning_agents.skills.severity import from_version_jump
from morning_agents.skills.timing import elapsed_ms, ms_timer

_client = anthropic.AsyncAnthropic()
logger = logging.getLogger(__name__)

# Packages are sent to Claude in batches, so the reply stays well inside
# max_tokens however many packages are outdated. One call with 2048 tokens
# was cut off mid-JSON on a machine with 37 outdated packages.
BATCH_SIZE = 20
BATCH_MAX_TOKENS = 4096


class BrewmasterAgent(BaseAgent):
    name = "brewmaster"
    display_name = "🍺 Brewmaster"
    mcp_servers = ["homebrew-mcp"]
    model = HAIKU

    def get_system_prompt(self) -> str:
        return (
            "You are a macOS development environment specialist. "
            "Your job is to check Homebrew for outdated packages and assess each one. "
            "For each outdated package: classify the version jump (patch/minor/major), "
            "assess risk, and recommend action. Flag any brew doctor warnings. "
            "Be concise and specific. "
            'When a package already has a "jump" field, it was computed from the versions: '
            "use that value and keep your detail consistent with it. "
            "Always respond with valid JSON matching this shape:\n"
            '{"findings": [{"package": str, '
            '"jump": "patch"|"minor"|"major"|"unknown", "detail": str}], '
            '"doctor_warnings": [str]}'
        )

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

    async def run(self, sessions: dict[str, ClientSession], upstream: dict | None = None) -> AgentResult:
        started_at = datetime.now(tz=timezone.utc)
        session = sessions["homebrew-mcp"]
        tool_calls: list[ToolCall] = []
        findings: list[Finding] = []

        # ── Steps 1+2: list outdated + doctor status (concurrent) ────────────
        with ms_timer() as elapsed:
            outdated_result, doctor_result = await asyncio.gather(
                call_tool(session, "list_outdated", {}),
                call_tool(session, "get_doctor_status", {}),
            )
        # Both calls share wall-clock elapsed time since they ran concurrently.
        tool_calls.append(ToolCall(tool="list_outdated", server="homebrew-mcp", duration_ms=elapsed[0], success=True))
        tool_calls.append(ToolCall(tool="get_doctor_status", server="homebrew-mcp", duration_ms=elapsed[0], success=True))
        outdated = parse_tool_result(outdated_result)
        doctor = parse_tool_result(doctor_result)

        if "error" in outdated:
            return self._error(started_at, tool_calls, f"homebrew-mcp list_outdated failed: {outdated['error']}")

        # ── Step 3: Claude reasoning, one call per batch of packages ──────────
        all_packages = outdated.get("formulae", []) + outdated.get("casks", [])
        tool_warnings = [w for w in doctor.get("warnings", []) if isinstance(w, str)]

        def _for_claude(pkg: dict) -> dict:
            jump = classify(str(pkg.get("current", "")), str(pkg.get("latest", "")))
            return pkg if jump == "unknown" else {**pkg, "jump": jump}

        for_claude = [_for_claude(p) for p in all_packages]
        batches = [for_claude[i:i + BATCH_SIZE] for i in range(0, len(for_claude), BATCH_SIZE)]
        if not batches and tool_warnings:
            batches = [[]]  # nothing outdated, but the warnings still need wording

        def _prompt(index: int, batch: list[dict]) -> str:
            content = f"Outdated packages ({len(batch)} in this batch):\n" + json.dumps(batch, indent=2)
            if index == 0:
                content += (
                    f"\n\nBrew doctor healthy: {doctor.get('healthy')}\n"
                    f"Doctor warnings: {json.dumps(tool_warnings)}"
                )
            else:
                content += "\n\nBrew doctor is reported with another batch. Return an empty doctor_warnings list."
            return content

        async def _assess(index: int, batch: list[dict]):
            return await _client.messages.create(
                model=self.model,
                max_tokens=BATCH_MAX_TOKENS,
                system=self.get_system_prompt(),
                messages=[{"role": "user", "content": _prompt(index, batch)}],
            )

        with ms_timer() as elapsed:
            responses = await asyncio.gather(*(_assess(i, b) for i, b in enumerate(batches)))
        for _ in responses:
            tool_calls.append(ToolCall(tool="messages.create", server="anthropic", duration_ms=elapsed[0], success=True))

        # ── Step 4: parse Claude's replies ────────────────────────────────────
        assessed: dict[str, dict] = {}
        claude_warnings: list[str] = []
        for response in responses:
            logger.info("model reply (stop_reason=%s):\n%s", response.stop_reason, response.content[0].text)
            try:
                parsed = extract_json(response.content[0].text)
            except json.JSONDecodeError:
                return self._error(started_at, tool_calls, parse_failure_message(response))
            for item in parsed.get("findings", []):
                if isinstance(item, dict) and item.get("package"):
                    assessed[str(item["package"]).lower()] = item
            claude_warnings += [w for w in parsed.get("doctor_warnings", []) if isinstance(w, str)]

        now = datetime.now(tz=timezone.utc)

        # ── Step 5: one Finding per package homebrew reported ─────────────────
        # Names and versions come from the tool, not from Claude's echo of them,
        # so a package Claude skips or misquotes still gets a correct finding.
        for i, pkg in enumerate(all_packages, start=1):
            name = str(pkg.get("name", "?"))
            current = str(pkg.get("current", "?"))
            latest = str(pkg.get("latest", "?"))
            item = assessed.get(name.lower(), {})
            jump = classify(current, latest)
            if jump == "unknown":
                jump = item.get("jump", "unknown")
            severity = from_version_jump(jump)

            findings.append(Finding(
                id=f"brew-{i:03d}",
                source_agent=self.name,
                category="safe_upgrade" if severity == Severity.info else "outdated_package",
                severity=severity,
                title=f"{name}: {current} → {latest} ({jump})",
                detail=str(item.get("detail") or ""),
                metadata={
                    "tool_id": name.lower(),
                    "package": name,
                    "current_version": current,
                    "latest_version": latest,
                    "version_jump": jump,
                    "source": "homebrew",
                },
                timestamp=now,
            ))

        # ── Step 6: one Finding per brew doctor warning ───────────────────────
        # The title is brew doctor's own text. Claude's wording is used only when
        # it gave one per warning, so there is no doubt which is which.
        if not tool_warnings and doctor.get("healthy") is not True:
            tool_warnings = ["brew doctor did not report a healthy system. Run it yourself to see why."]
        details = claude_warnings if len(claude_warnings) == len(tool_warnings) else tool_warnings
        for i, (warning, detail) in enumerate(zip(tool_warnings, details), start=1):
            headline = (warning.splitlines() or [""])[0].removeprefix("Warning: ")
            findings.append(Finding(
                id=f"brew-doc-{i:03d}",
                source_agent=self.name,
                category="doctor_warning",
                severity=Severity.warning,
                title=f"brew doctor: {headline[:60]}{'...' if len(headline) > 60 else ''}",
                detail=detail,
                metadata={"tool_id": "brew_doctor", "source": "brew_doctor"},
                timestamp=now,
            ))

        if not findings:
            findings.append(Finding(
                id="brew-000",
                source_agent=self.name,
                category="all_clear",
                severity=Severity.info,
                title="Homebrew is up to date",
                detail="No outdated packages and brew doctor reports no issues.",
                metadata={"tool_id": "homebrew"},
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
