from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone

import anthropic
from mcp import ClientSession

from morning_agents.agents.base import BaseAgent
from morning_agents.contracts.models import (
    AgentResult,
    AgentStatus,
    Finding,
    Severity,
    ToolCall,
)
from morning_agents.skills.mcp_utils import call_tool, extract_json, parse_failure_message, strip_fences
from morning_agents.skills.time_context import relative_time
from morning_agents.skills.timing import elapsed_ms, ms_timer

_client = anthropic.AsyncAnthropic()
logger = logging.getLogger(__name__)

_PRIORITY_TO_SEVERITY = {
    "action": Severity.action_needed,
    "warning": Severity.warning,
    "info": Severity.info,
}

# Shown when Claude wrote nothing about a pull request.
REVIEW_FALLBACK = "Awaiting your review."
OWN_FALLBACK = "Your open PR."

PAGE_SIZE = 20  # per search

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "")

# TODO: handle multiple GitHub PATs (e.g. personal + work accounts).
# Currently a single GITHUB_TOKEN is passed to github-mcp-server at startup,
# so queries only hit one account. Need to think through how to parameterize
# the server config or run multiple instances with different tokens.


class GitHubSearchError(Exception):
    """The GitHub search did not return a list of pull requests."""


def parse_search_result(result) -> tuple[list[dict], int]:
    """Return the pull requests in a search_pull_requests result, and how many matched in all.

    Raises GitHubSearchError when the tool reported an error or returned
    something that is not a search result, such as a rejected token.
    """
    text = result.content[0].text if result.content else ""
    if getattr(result, "isError", False):
        raise GitHubSearchError(text[:200] or "the tool returned an error")
    try:
        data = json.loads(strip_fences(text))
    except json.JSONDecodeError:
        raise GitHubSearchError(f"unreadable response: {text[:200]}") from None
    if isinstance(data, list):
        return data, len(data)
    # GitHub search returns {"total_count": N, "items": [...]}. With no
    # matches, github-mcp-server leaves "items" out entirely:
    # {"total_count": 0, "incomplete_results": false, "search_type": "lexical"}
    if isinstance(data, dict):
        if isinstance(data.get("items"), list):
            return data["items"], data.get("total_count", len(data["items"]))
        if data.get("total_count") == 0 and "items" not in data:
            return [], 0
    raise GitHubSearchError(f"unexpected response: {text[:200]}")


def repo_name(pr: dict) -> str:
    """owner/repo for a pull request in a search result."""
    # https://api.github.com/repos/owner/repo or https://github.com/owner/repo/pull/12
    url = pr.get("repository_url") or str(pr.get("html_url", "")).split("/pull/")[0]
    return "/".join(str(url).rstrip("/").split("/")[-2:]) or "?"


def pr_ref(pr: dict) -> str:
    """The one name for a pull request that Claude is given and has to answer with."""
    return f"{repo_name(pr)}#{pr.get('number', '?')}"


def pr_key(pr: dict) -> str:
    """Identifies a pull request. Numbers repeat across repos, so a number alone does not."""
    return pr_ref(pr).lower()


def for_claude(pr: dict) -> dict:
    """What Claude needs to judge a pull request.

    The full search result also has the body, internal ids and API links. They are
    left out: the prompt says Claude is not given them, and "pr" is then the only
    thing it can name a pull request by.
    """
    entry = {
        "pr": pr_ref(pr),
        "title": pr.get("title"),
        "url": pr.get("html_url"),
        "author": (pr.get("user") or {}).get("login"),
        "draft": pr.get("draft", False),
        "labels": [label.get("name") if isinstance(label, dict) else label for label in pr.get("labels") or []],
    }
    for field in ("created_at", "updated_at"):
        if value := pr.get(field):
            entry[field] = value
            try:
                entry[f"{field}_relative"] = relative_time(datetime.fromisoformat(value.replace("Z", "+00:00")))
            except Exception:
                pass
    return entry


def match_assessments(items: list, prs: list[dict]) -> dict[str, dict]:
    """Pair Claude's findings with the pull requests they are about, by pr_key.

    A finding about a pull request GitHub did not return is dropped. A repo
    given without its owner is accepted when only one pull request fits.
    """
    keys = [pr_key(pr) for pr in prs]
    matched: dict[str, dict] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        ref = str(item.get("pr", "")).lower()
        fits = [k for k in keys if k == ref] or [k for k in keys if k.split("/")[-1] == ref]
        if len(fits) == 1:
            matched[fits[0]] = item
    return matched


class PRQueueAgent(BaseAgent):
    name = "pr_queue"
    display_name = "🔀 PR Queue"
    mcp_servers = ["github-mcp"]
    required_env = ["GITHUB_TOKEN", "GITHUB_USERNAME"]

    def get_system_prompt(self) -> str:
        return (
            "You are a GitHub pull request triage specialist. "
            "Your job is to analyze pull requests and determine what needs immediate attention. "
            "For PRs awaiting the user's review: flag if they look urgent or stale. "
            "For the user's own open PRs: flag if they have been open too long without merge. "
            "You are given titles, dates, labels and authors only. You are not given CI results, "
            "review comments or diffs, so do not say anything about them. "
            "Return exactly one finding for every PR you are given, with its \"pr\" value copied exactly. "
            "Be concise and actionable. "
            "Always respond with valid JSON matching this shape:\n"
            '{"findings": [{"pr": str, '
            '"severity": "action"|"warning"|"info", "detail": str}]}'
        )

    async def run(self, sessions: dict[str, ClientSession], upstream: dict | None = None) -> AgentResult:
        started_at = datetime.now(tz=timezone.utc)
        session = sessions["github-mcp"]
        tool_calls: list[ToolCall] = []
        findings: list[Finding] = []

        # ── Step 1: discover available tools ─────────────────────────────────
        tools_result = await session.list_tools()
        available_tools = {t.name for t in tools_result.tools}

        # ── Step 2: search for PRs needing review + own open PRs ─────────────
        review_query = f"is:pr is:open review-requested:{GITHUB_USERNAME}"
        author_query = f"is:pr is:open author:{GITHUB_USERNAME}"

        review_result = None
        author_result = None

        if "search_pull_requests" in available_tools:
            with ms_timer() as elapsed:
                review_result, author_result = await asyncio.gather(
                    call_tool(session, "search_pull_requests", {"query": review_query, "perPage": PAGE_SIZE}),
                    call_tool(session, "search_pull_requests", {"query": author_query, "perPage": PAGE_SIZE}),
                )
            tool_calls.append(ToolCall(
                tool="search_pull_requests",
                server="github-mcp",
                duration_ms=elapsed[0],
                success=True,
            ))
            tool_calls.append(ToolCall(
                tool="search_pull_requests",
                server="github-mcp",
                duration_ms=elapsed[0],
                success=True,
            ))

        # Parse raw results — the github-mcp server returns content as text.
        # A failed search must surface as an error: treating it as "no PRs"
        # would report an all-clear when GitHub rejected the token.
        try:
            if review_result is None or author_result is None:
                raise GitHubSearchError("github-mcp does not offer the search_pull_requests tool")
            review_prs, review_total = parse_search_result(review_result)
            author_prs, author_total = parse_search_result(author_result)
        except GitHubSearchError as exc:
            failed_calls = [tc.model_copy(update={"success": False}) for tc in tool_calls]
            return self._error(started_at, failed_calls, f"GitHub search failed: {exc}")

        seen: set[str] = set()
        all_prs: list[dict] = []
        for pr in review_prs + author_prs:
            key = pr_key(pr)
            if key not in seen:
                seen.add(key)
                all_prs.append(pr)

        # All-clear case
        if not all_prs:
            now = datetime.now(tz=timezone.utc)
            findings.append(Finding(
                id="pr-000",
                source_agent=self.name,
                category="all_clear",
                severity=Severity.info,
                title="No PRs need your attention",
                detail="No PRs awaiting review and no open PRs authored by you.",
                metadata={"tool_id": "github_pr"},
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

        # ── Step 3: Claude reasoning ──────────────────────────────────────────
        # Someone can ask for your review on your own PR; it is listed once, under reviews.
        review_keys = {pr_key(pr) for pr in review_prs}
        to_review = [p for p in all_prs if pr_key(p) in review_keys]
        own = [p for p in all_prs if pr_key(p) not in review_keys]
        user_content = (
            f"GitHub username: {GITHUB_USERNAME}\n\n"
            f"PRs awaiting the user's review ({len(to_review)}):\n"
            + json.dumps([for_claude(p) for p in to_review], indent=2)
            + f"\n\nThe user's own open PRs ({len(own)}):\n"
            + json.dumps([for_claude(p) for p in own], indent=2)
        )

        with ms_timer() as elapsed:
            response = await _client.messages.create(
                model=self.model,
                max_tokens=8192,  # up to 40 PRs, one finding each
                system=self.get_system_prompt(),
                messages=[{"role": "user", "content": user_content}],
            )
        tool_calls.append(ToolCall(
            tool="messages.create",
            server="anthropic",
            duration_ms=elapsed[0],
            success=True,
        ))

        # ── Step 4: parse Claude response into Findings ───────────────────────
        logger.info("model reply (stop_reason=%s):\n%s", response.stop_reason, response.content[0].text)
        try:
            parsed = extract_json(response.content[0].text)
        except json.JSONDecodeError:
            return self._error(started_at, tool_calls, parse_failure_message(response))

        now = datetime.now(tz=timezone.utc)

        # One finding per PR GitHub returned. Repo, number, title and link come from
        # GitHub; Claude sets the priority and writes the detail. A PR Claude skips
        # is still reported, so a thin reply can't turn into an all-clear.
        assessed = match_assessments(parsed.get("findings", []), all_prs)

        for i, pr in enumerate(all_prs, start=1):
            key = pr_key(pr)
            awaiting_review = key in review_keys
            item = assessed.get(key, {})
            fallback = Severity.warning if awaiting_review else Severity.info
            severity = _PRIORITY_TO_SEVERITY.get(str(item.get("severity")), fallback)
            number = str(pr.get("number", "?"))

            findings.append(Finding(
                id=f"pr-{i:03d}",
                source_agent=self.name,
                category="pr_review" if awaiting_review else "pr_update",
                severity=severity,
                title=f"{pr_ref(pr)}: {pr.get('title', '?')}",
                detail=str(item.get("detail") or (REVIEW_FALLBACK if awaiting_review else OWN_FALLBACK)),
                metadata={
                    "tool_id": "github_pr",
                    "pr_id": number,
                    "pr_title": str(pr.get("title", "")),
                    "repo": repo_name(pr),
                    "url": pr.get("html_url"),
                    "source": "github",
                },
                timestamp=now,
            ))

        for name, total, prs, label in (
            ("review", review_total, review_prs, "more PRs awaiting your review"),
            ("own", author_total, author_prs, "more open PRs of yours"),
        ):
            if (extra := total - len(prs)) > 0:
                findings.append(Finding(
                    id=f"pr-more-{name}",
                    source_agent=self.name,
                    category="not_shown",
                    severity=Severity.warning,
                    title=f"{extra} {label}",
                    detail=f"Only the first {len(prs)} are listed here. See the rest at https://github.com/pulls.",
                    metadata={"tool_id": "github_pr", "source": "github"},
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
