"""Plain-Python coverage check for Brewmaster golden cases. No model involved."""
from __future__ import annotations

from morning_agents.contracts.models import AgentResult


def missing_packages(list_outdated_output: dict, result: AgentResult) -> list[str]:
    """Names from the frozen list_outdated output that have no finding."""
    expected = [
        str(p["name"]).lower()
        for p in list_outdated_output.get("formulae", []) + list_outdated_output.get("casks", [])
    ]
    reported = {str(f.metadata.get("tool_id", "")).lower() for f in result.findings}
    return [name for name in expected if name not in reported]
