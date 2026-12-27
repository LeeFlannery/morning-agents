"""Sort the suite into three groups so CI can pick what to run.

  golden  evals/test_golden_*.py. Frozen fixtures in, LLM judge out.
          Needs ANTHROPIC_API_KEY. No Mac tools.
  live    Talks to real MCP servers (brew, bun, github-mcp-server) and the
          Claude API. Meant for a developer's Mac.
  (none)  Everything else. No keys, no network.

Usage:
    uv run pytest -m "not golden and not live"   # free tests
    uv run pytest -m golden                      # golden evals
    uv run pytest                                # everything
"""
from __future__ import annotations

import os

import pytest

# The agent and judge modules build an API client on import, which needs a key
# to exist. A real key, when there is one, is left alone.
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")

LIVE_FILES = {
    "test_brewmaster.py",
    "test_devenv.py",
    "test_homebrew_mcp.py",
    "test_orchestrator.py",
    "test_pr_queue.py",
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        name = item.path.name
        if name.startswith("test_golden_"):
            item.add_marker(pytest.mark.golden)
        elif name in LIVE_FILES:
            item.add_marker(pytest.mark.live)
