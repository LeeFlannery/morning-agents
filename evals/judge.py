from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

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


# The judge fills the fields in this order. With `passed` first it had to answer
# before it reasoned, and could record a fail while writing "criterion is met".
VERDICT_TOOL = {
    "name": "record_verdict",
    "description": "Record whether the agent's findings meet the criterion.",
    "input_schema": {
        "type": "object",
        "properties": {
            "reasoning": {"type": "string", "description": "Short step-by-step explanation."},
            "passed": {"type": "boolean", "description": "The conclusion of the reasoning."},
        },
        "required": ["reasoning", "passed"],
    },
}


@dataclass
class CheckResult:
    check_id: str
    passed: bool
    reasoning: str


async def judge_agent_output(
    agent_name: str,
    findings: list[dict],
    criteria: dict,
    frozen_input: dict,
    recheck_failures: bool = True,
) -> list[CheckResult]:
    """Grade an agent's findings against each criterion using the judge model.

    A check that fails is put to the judge twice more, and passes only if both
    disagree with the first verdict. Every check has to pass, so one stray
    verdict must not fail a pull request. `recheck_failures=False` asks once.
    """
    async def _ask(check: dict) -> CheckResult:
        prompt = _build_judge_prompt(agent_name, findings, check, frozen_input)
        response = await _client.messages.create(
            model=JUDGE_MODEL,
            max_tokens=1024,
            tools=[VERDICT_TOOL],
            tool_choice={"type": "tool", "name": VERDICT_TOOL["name"]},
            messages=[{"role": "user", "content": prompt}],
        )
        return _parse_judge_response(check["id"], response)

    async def _judge_one(check: dict) -> CheckResult:
        first = await _ask(check)
        if first.passed or not recheck_failures:
            return first
        again = await asyncio.gather(_ask(check), _ask(check))
        return again[0] if all(r.passed for r in again) else first

    return list(await asyncio.gather(*(_judge_one(c) for c in criteria["checks"])))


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
Finding match filter: {json.dumps(check.get("finding_match", {}))}
</criterion>

Think step by step:
1. Find the relevant finding(s) that match the filter (if any)
2. Check whether the finding(s) meet the criterion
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
