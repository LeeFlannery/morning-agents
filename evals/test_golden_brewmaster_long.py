"""Golden test for BrewmasterAgent with a long package list (47 packages). Requires ANTHROPIC_API_KEY."""
import asyncio
import json
from pathlib import Path

import pytest
import yaml

from evals.coverage import missing_packages
from evals.judge import judge_agent_output
from evals.mocks import MockMCPSession

GOLDEN_DIR = Path("evals/golden/brewmaster_long")


@pytest.fixture(scope="module")
def frozen_data() -> dict:
    outdated = json.loads((GOLDEN_DIR / "outdated_packages.json").read_text())
    doctor = json.loads((GOLDEN_DIR / "doctor_warnings.json").read_text())
    return {
        "list_outdated": outdated["output"],
        "get_doctor_status": doctor["output"],
    }


@pytest.fixture(scope="module")
def criteria() -> dict:
    return yaml.safe_load((GOLDEN_DIR / "criteria.yaml").read_text())


@pytest.fixture(scope="module")
async def agent_output(frozen_data):
    from morning_agents.agents.brewmaster import BrewmasterAgent
    from morning_agents.orchestrator.resources import ResourceContext

    ctx = ResourceContext(
        semaphore=asyncio.Semaphore(4),
        workspace_root=Path("/tmp/morning-agents-eval"),
        briefing_id="eval",
    )
    agent = BrewmasterAgent(resources=ctx)
    mock_session = MockMCPSession(frozen_data)
    result = await agent.run(
        sessions={"homebrew-mcp": mock_session},
        upstream=None,
    )
    result.compute_summary()
    return result


async def test_every_package_has_a_finding(agent_output, frozen_data):
    """Counted in plain Python: a judge can miss a gap in a long list."""
    assert agent_output.status.value == "success", agent_output.error
    assert missing_packages(frozen_data["list_outdated"], agent_output) == []
    package_findings = [f for f in agent_output.findings if f.metadata.get("source") == "homebrew"]
    expected = len(frozen_data["list_outdated"]["formulae"]) + len(frozen_data["list_outdated"]["casks"])
    assert len(package_findings) == expected
    assert any(f.category == "doctor_warning" for f in agent_output.findings)


# Start, middle and end of the list. Code sets these, so check them in code too.
@pytest.mark.parametrize(
    ("package", "jump", "severity"),
    [
        ("node", "major", "action_needed"),
        ("imagemagick", "patch", "info"),
        ("gh", "minor", "warning"),
        ("raycast", "patch", "info"),
    ],
)
async def test_sampled_packages_have_the_right_jump_and_severity(agent_output, package, jump, severity):
    finding = next(f for f in agent_output.findings if f.metadata.get("tool_id") == package)
    assert finding.metadata["version_jump"] == jump
    assert finding.severity.value == severity


async def test_golden_brewmaster_long(agent_output, criteria, frozen_data):
    assert agent_output.status.value == "success", agent_output.error
    verdict = await judge_agent_output(
        agent_name="brewmaster",
        findings=[f.model_dump() for f in agent_output.findings],
        criteria=criteria,
        frozen_input=frozen_data,
    )
    for r in verdict.results:
        status = "PASS" if r.passed else "FAIL"
        print(f"  [{status}] {r.check_id}: {r.reasoning[:120]}")
    print(f"\n  Score: {verdict.score:.0%} ({verdict.passed}/{verdict.total_checks})")
    assert verdict.score >= 0.8, f"Brewmaster quality below threshold: {verdict.score:.0%}"
