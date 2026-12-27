from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field

import anthropic

from morning_agents.config import JUDGE_MODEL

_client = anthropic.AsyncAnthropic()


# Limit on each JSON block in the judge prompt. The judge must see everything
# it grades: at 3000 characters it never saw Brewmaster's last finding. A
# block over the limit raises instead of being cut silently.
MAX_PROMPT_CHARS = 150_000


def _block(label: str, value: object) -> str:
    text = json.dumps(value, indent=2, default=str)
    if len(text) > MAX_PROMPT_CHARS:
        raise ValueError(
            f"{label} is {len(text)} characters, over the judge's {MAX_PROMPT_CHARS} limit. "
            "Shrink the fixture or raise MAX_PROMPT_CHARS; the judge is never shown a cut-off list."
        )
    return text


VERDICT_TOOL = {
    "name": "record_verdict",
    "description": "Record whether the agent's findings meet the criterion.",
    "input_schema": {
        "type": "object",
        "properties": {
            "passed": {"type": "boolean"},
            "reasoning": {"type": "string", "description": "Short step-by-step explanation."},
        },
        "required": ["passed", "reasoning"],
    },
}


@dataclass
class CheckResult:
    check_id: str
    passed: bool
    reasoning: str


@dataclass
class JudgeVerdict:
    agent_name: str
    total_checks: int
    passed: int
    failed: int
    score: float
    results: list[CheckResult] = field(default_factory=list)


async def judge_agent_output(
    agent_name: str,
    findings: list[dict],
    criteria: dict,
    frozen_input: dict,
) -> JudgeVerdict:
    """Grade an agent's findings against expected criteria using Haiku."""
    async def _judge_one(check: dict) -> CheckResult:
        prompt = _build_judge_prompt(agent_name, findings, check, frozen_input)
        response = await _client.messages.create(
            model=JUDGE_MODEL,
            max_tokens=1024,
            tools=[VERDICT_TOOL],
            tool_choice={"type": "tool", "name": VERDICT_TOOL["name"]},
            messages=[{"role": "user", "content": prompt}],
        )
        return _parse_judge_response(check["id"], response)

    results = await asyncio.gather(*(_judge_one(c) for c in criteria["checks"]))
    passed = sum(1 for r in results if r.passed)
    return JudgeVerdict(
        agent_name=agent_name,
        total_checks=len(results),
        passed=passed,
        failed=len(results) - passed,
        score=passed / len(results) if results else 0.0,
        results=list(results),
    )


def _build_judge_prompt(
    agent_name: str,
    findings: list[dict],
    check: dict,
    frozen_input: dict,
) -> str:
    return f"""You are an evaluation judge for an AI agent called "{agent_name}".

The agent received this input data:
<input>
{_block("The frozen input", frozen_input)}
</input>

The agent produced these findings:
<findings>
{_block("The findings list", findings)}
</findings>

Evaluate this specific criterion:
<criterion>
ID: {check["id"]}
Description: {check["description"]}
Expected: {json.dumps(check.get("expected", {}))}
Finding match filter: {json.dumps(check.get("finding_match", {}))}
</criterion>

Think step by step:
1. Find the relevant finding(s) that match the filter (if any)
2. Check whether the finding(s) meet the expected criteria
3. State your conclusion

Record your verdict with the record_verdict tool."""


def _parse_judge_response(check_id: str, response: anthropic.types.Message) -> CheckResult:
    """Read the verdict from the forced tool call.

    The API returns the tool input as a parsed object, so quotes or prose in
    the judge's reasoning can't break the verdict the way hand-written JSON can.
    """
    for block in response.content:
        if block.type == "tool_use" and isinstance(block.input, dict) and "passed" in block.input:
            return CheckResult(
                check_id=check_id,
                passed=bool(block.input["passed"]),
                reasoning=str(block.input.get("reasoning", "No reasoning provided")),
            )
    return CheckResult(
        check_id=check_id,
        passed=False,
        reasoning=f"Judge returned no verdict (stop_reason={response.stop_reason})",
    )
