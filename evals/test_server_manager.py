"""ServerManager opens and closes real stdio servers cleanly. No keys, no network."""
from __future__ import annotations

import os
import runpy
import sys

import pytest
from mcp import StdioServerParameters

from morning_agents import config
from morning_agents.orchestrator import server_manager
from morning_agents.orchestrator.server_manager import ServerManager

SERVER = """
import os, pathlib, sys
from mcp.server.fastmcp import FastMCP
pathlib.Path(sys.argv[1]).write_text(str(os.getpid()))
FastMCP("test").run()
"""


def _python(code: str, *args: str) -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-c", code, *args])


async def test_servers_start_and_close_without_a_word(monkeypatch, capfd, tmp_path) -> None:
    pids = [tmp_path / "a", tmp_path / "b"]
    monkeypatch.setattr(server_manager, "SERVER_REGISTRY", {p.name: _python(SERVER, str(p)) for p in pids})
    manager = ServerManager()
    await manager.start_servers({"a", "b"})
    assert manager.active_server_names == {"a", "b"}
    await manager.get_all_sessions()["a"].list_tools()
    await manager.shutdown()

    assert "[ServerManager]" not in capfd.readouterr().err
    for path in pids:
        with pytest.raises(ProcessLookupError):
            os.kill(int(path.read_text()), 0)


async def test_a_broken_server_does_not_stop_the_others(monkeypatch, capfd, tmp_path) -> None:
    monkeypatch.setattr(server_manager, "START_TIMEOUT", 5.0)
    monkeypatch.setattr(server_manager, "SERVER_REGISTRY", {
        "good": _python(SERVER, str(tmp_path / "pid")),
        "exits": _python("raise SystemExit(1)"),
        "absent": StdioServerParameters(command="no-such-command-here"),
    })
    manager = ServerManager()
    await manager.start_servers({"good", "exits", "absent"})
    assert manager.active_server_names == {"good"}
    await manager.shutdown()

    err = capfd.readouterr().err
    assert "failed to start 'exits': Connection closed" in err
    assert "failed to start 'absent'" in err and "no-such-command-here" in err


async def test_a_silent_server_times_out(monkeypatch, capfd) -> None:
    monkeypatch.setattr(server_manager, "START_TIMEOUT", 0.5)
    monkeypatch.setattr(server_manager, "SERVER_REGISTRY", {"silent": _python("import time; time.sleep(60)")})
    manager = ServerManager()
    await manager.start_servers({"silent"})
    assert manager.active_server_names == set()
    await manager.shutdown()
    assert "failed to start 'silent': no response within" in capfd.readouterr().err


def test_both_local_servers_get_the_users_path(monkeypatch) -> None:
    """As `uv run` starts us: this project's .venv/bin first on PATH."""
    monkeypatch.setenv("PATH", os.pathsep.join([os.path.join(sys.prefix, "bin"), "/Users/me/bin", "/usr/bin"]))
    registry = runpy.run_path(config.__file__)["SERVER_REGISTRY"]  # reads PATH when it loads
    for name in ("homebrew-mcp", "devenv-mcp"):
        assert registry[name].env["PATH"] == "/Users/me/bin:/usr/bin"
