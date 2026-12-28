import os
import sys
from importlib.metadata import version

from mcp import StdioServerParameters


def user_path(path: str, venv: str) -> str:
    """PATH as the user's terminal has it.

    `uv run` puts this project's .venv/bin first. Left in, DevEnv would report
    our Python as the user's.
    """
    return os.pathsep.join(p for p in path.split(os.pathsep) if p != os.path.join(venv, "bin"))


_LOCAL_ENV = {"PATH": user_path(os.environ.get("PATH", ""), sys.prefix)}

HOMEBREW_MCP = StdioServerParameters(
    command="bun",
    args=["run", "mcp-servers/homebrew-mcp/index.ts"],
    env=_LOCAL_ENV,
)

DEVENV_MCP = StdioServerParameters(
    command="bun",
    args=["run", "mcp-servers/devenv-mcp/index.ts"],
    env=_LOCAL_ENV,
)

GITHUB_MCP = StdioServerParameters(
    command="github-mcp-server",
    args=["stdio"],
    env={
        "GITHUB_PERSONAL_ACCESS_TOKEN": os.environ.get("GITHUB_TOKEN", ""),
        "GITHUB_READ_ONLY": "1",
        "GITHUB_TOOLSETS": "pull_requests,notifications",
    },
)

MODEL = "claude-sonnet-4-6"
HAIKU = "claude-haiku-4-5-20251001"
JUDGE_MODEL = HAIKU
VERSION = version("morning-agents")  # set in pyproject.toml
MAX_CONCURRENT_API_CALLS = 4

SERVER_REGISTRY: dict[str, StdioServerParameters] = {
    "homebrew-mcp": HOMEBREW_MCP,
    "devenv-mcp": DEVENV_MCP,
    "github-mcp": GITHUB_MCP,
}
