"""Unit tests for how the judge's verdict is read and rechecked. No API calls."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from evals import judge


def _response(*blocks, stop_reason: str = "tool_use") -> SimpleNamespace:
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason)


def _verdict(**tool_input) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", name="record_verdict", input=tool_input)


def test_reads_a_passing_verdict() -> None:
    result = judge._parse_judge_response("c1", _response(_verdict(passed=True, reasoning='PR "45" is listed')))
    assert result.passed is True
    assert result.reasoning == 'PR "45" is listed'


def test_judge_reasons_before_its_verdict() -> None:
    schema = judge.VERDICT_TOOL["input_schema"]
    assert list(schema["properties"]) == schema["required"] == ["reasoning", "passed"]


def test_reads_a_failing_verdict() -> None:
    result = judge._parse_judge_response("c1", _response(_verdict(passed=False, reasoning="missing")))
    assert result.passed is False


def test_cut_off_reply_fails_and_says_why() -> None:
    text_only = SimpleNamespace(type="text", text="Step 1: ...")
    result = judge._parse_judge_response("c1", _response(text_only, stop_reason="max_tokens"))
    assert result.passed is False
    assert "max_tokens" in result.reasoning


def test_judge_prompt_includes_the_last_finding() -> None:
    findings = [{"id": f"brew-{i:03d}", "detail": "x" * 600} for i in range(1, 7)]
    findings.append({"id": "brew-doc-001", "detail": "node is not writable"})
    prompt = judge._build_judge_prompt("brewmaster", findings, {"id": "c1", "description": "d"}, {})
    assert "brew-doc-001" in prompt


def test_judge_sees_all_of_a_long_findings_list() -> None:
    import json
    from pathlib import Path

    golden = Path("evals/golden/brewmaster_long")
    outdated = json.loads((golden / "outdated_packages.json").read_text())["output"]
    packages = outdated["formulae"] + outdated["casks"]
    assert len(packages) >= 40
    findings = [
        {"id": f"brew-{i:03d}", "title": p["name"], "detail": "x" * 300, "metadata": {"tool_id": p["name"]}}
        for i, p in enumerate(packages, start=1)
    ]
    findings.append({"id": "brew-doc-001", "detail": "deprecated formulae"})
    prompt = judge._build_judge_prompt("brewmaster", findings, {"id": "c1", "description": "d"}, {"list_outdated": outdated})
    for p in packages:
        assert f'"tool_id": "{p["name"]}"' in prompt
    assert "brew-doc-001" in prompt


def test_judge_refuses_input_it_would_have_to_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(judge, "MAX_PROMPT_CHARS", 100)
    with pytest.raises(ValueError, match="over the judge's"):
        judge._build_judge_prompt("a", [{"detail": "x" * 500}], {"id": "c1", "description": "d"}, {})


@pytest.mark.parametrize(
    "verdicts, recheck, passed",
    [
        ([True], True, True),
        ([False, True, True], True, True),
        ([False, True, False], True, False),
        ([False, False, False], True, False),
        ([False], False, False),
    ],
)
async def test_a_failed_check_passes_only_if_both_rechecks_do(monkeypatch, verdicts, recheck, passed) -> None:
    left = list(verdicts)

    async def create(**_kwargs) -> SimpleNamespace:
        return _response(_verdict(passed=left.pop(0), reasoning=""))

    monkeypatch.setattr(judge, "_client", SimpleNamespace(messages=SimpleNamespace(create=create)))
    criteria = {"checks": [{"id": "c1", "description": "d"}]}
    [result] = await judge.judge_agent_output("a", [], criteria, {}, recheck_failures=recheck)
    assert result.passed is passed
    assert left == []  # every verdict was asked for, and no more
