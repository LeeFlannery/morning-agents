from __future__ import annotations

import asyncio
import sys

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from morning_agents.config import SERVER_REGISTRY

START_TIMEOUT = 15.0  # seconds


class ServerManager:
    """
    Manages MCP server lifecycles. Starts only the servers that enabled
    agents actually need. Provides connected ClientSession objects keyed
    by server name.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, ClientSession] = {}
        self._stop = asyncio.Event()
        self._tasks: list[asyncio.Task[None]] = []

    @property
    def active_server_names(self) -> set[str]:
        return set(self._sessions.keys())

    def get_sessions(self, server_names: list[str]) -> dict[str, ClientSession]:
        return {name: self._sessions[name] for name in server_names if name in self._sessions}

    def get_all_sessions(self) -> dict[str, ClientSession]:
        return dict(self._sessions)

    async def start_servers(self, needed: set[str]) -> None:
        known = {name for name in needed if name in SERVER_REGISTRY}
        for name in needed - known:
            print(f"[ServerManager] WARNING: '{name}' not in registry, skipping", file=sys.stderr)

        async def _start_safe(name: str) -> None:
            try:
                await self._start_one(name)
            except Exception as e:
                print(f"[ServerManager] ERROR: failed to start '{name}': {e}", file=sys.stderr)

        await asyncio.gather(*[_start_safe(name) for name in known])

    async def _start_one(self, name: str) -> None:
        started: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        task = asyncio.create_task(self._serve(name, started))
        self._tasks.append(task)
        try:
            await asyncio.wait_for(started, timeout=START_TIMEOUT)
        except TimeoutError:
            task.cancel()
            raise TimeoutError(f"no response within {START_TIMEOUT:.0f}s") from None

    async def _serve(self, name: str, started: asyncio.Future[None]) -> None:
        """Hold one server's connection open until shutdown.

        The MCP client has to be closed by the task that opened it, so each
        server gets a task that does both.
        """
        try:
            async with stdio_client(SERVER_REGISTRY[name]) as (read, write):
                async with ClientSession(read, write) as session:
                    try:
                        await session.initialize()
                    except Exception as e:
                        started.set_exception(e)
                        return
                    self._sessions[name] = session
                    started.set_result(None)
                    await self._stop.wait()
        except Exception as e:
            if started.done():
                print(f"[ServerManager] WARNING: '{name}' did not close cleanly: {e}", file=sys.stderr)
            else:
                started.set_exception(e)

    async def shutdown(self) -> None:
        self._stop.set()
        await asyncio.gather(*self._tasks, return_exceptions=True)
