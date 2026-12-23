"""Brewmaster with long package lists. No API calls: the Claude client is faked."""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from evals.mocks import MockMCPSession


def _packages(n: int) -> list[dict]:
    return [{"name": f"pkg{i}", "current": "1.0.0", "latest": "1.0.1", "pinned": False} for i in range(n)]


def _fixtures(n: int, warnings: list[str] | None = None) -> dict:
    return {
        "list_outdated": {"formulae": _packages(n), "casks": []},
        "get_doctor_status": {"healthy": not warnings, "warnings": warnings or []},
    }


def _reply(text: str, stop_reason: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop_reason)


class EchoClient:
    """Answers each batch with one finding per package it was sent."""

    def __init__(self, skip: set[str] | None = None, cut_off_batch: int | None = None) -> None:
        self.requests: list[dict] = []
        self.skip = skip or set()
        self.cut_off_batch = cut_off_batch
        self.messages = SimpleNamespace(create=self._create)

    async def _create(self, **kwargs) -> SimpleNamespace:
        index = len(self.requests)
        self.requests.append(kwargs)
        names = re.findall(r'"name": "(pkg\d+)"', kwargs["messages"][0]["content"])
        body = json.dumps(
            {
                "findings": [
                    {"package": n, "current": "9.9.9", "latest": "9.9.9", "jump": "major", "detail": f"About {n}."}
                    for n in names
                    if n not in self.skip
                ],
                "doctor_warnings": [],
            },
            indent=2,
        )
        if index == self.cut_off_batch:
            return _reply(body[: len(body) // 2], "max_tokens")
        return _reply(f"```json\n{body}\n```\n\n**Priority actions:** none.")


@pytest.fixture
def brewmaster(monkeypatch: pytest.MonkeyPatch):
    # The agent module builds an API client on import, which needs a key to exist.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    from morning_agents.agents import brewmaster as module

    return module


async def _run(module, monkeypatch, client, fixtures):
    monkeypatch.setattr(module, "_client", client)
    return await module.BrewmasterAgent().run({"homebrew-mcp": MockMCPSession(fixtures)})


@pytest.mark.parametrize("count", [1, 37, 100])
async def test_every_outdated_package_gets_a_finding(brewmaster, monkeypatch, count) -> None:
    client = EchoClient()
    result = await _run(brewmaster, monkeypatch, client, _fixtures(count))
    assert result.status.value == "success"
    assert [f.metadata["package"] for f in result.findings] == [f"pkg{i}" for i in range(count)]
    # No single request carries more than one batch of packages.
    assert len(client.requests) == -(-count // brewmaster.BATCH_SIZE)
    for request in client.requests:
        assert request["messages"][0]["content"].count('"name"') <= brewmaster.BATCH_SIZE


async def test_versions_come_from_homebrew_not_from_the_model(brewmaster, monkeypatch) -> None:
    result = await _run(brewmaster, monkeypatch, EchoClient(), _fixtures(3))
    first = result.findings[0]
    assert first.title == "pkg0: 1.0.0 → 1.0.1 (patch)"
    assert first.metadata["version_jump"] == "patch"
    assert first.detail == "About pkg0."


async def test_a_package_the_model_skips_is_still_reported(brewmaster, monkeypatch) -> None:
    result = await _run(brewmaster, monkeypatch, EchoClient(skip={"pkg1"}), _fixtures(3))
    assert [f.metadata["package"] for f in result.findings] == ["pkg0", "pkg1", "pkg2"]


async def test_cut_off_reply_is_an_error_that_says_so(brewmaster, monkeypatch) -> None:
    result = await _run(brewmaster, monkeypatch, EchoClient(cut_off_batch=1), _fixtures(45))
    assert result.status.value == "error"
    assert "cut off" in result.error and "max_tokens" in result.error
    assert result.findings == []


async def test_doctor_warning_survives_when_the_model_drops_it(brewmaster, monkeypatch) -> None:
    fixtures = _fixtures(2, warnings=["Warning: /usr/local/include/node is not writable."])
    result = await _run(brewmaster, monkeypatch, EchoClient(), fixtures)
    doctor = [f for f in result.findings if f.category == "doctor_warning"]
    assert len(doctor) == 1
    assert "not writable" in doctor[0].detail


async def test_homebrew_tool_error_is_an_error_not_an_all_clear(brewmaster, monkeypatch) -> None:
    fixtures = {
        "list_outdated": {"error": "brew not available or no output", "stderr": ""},
        "get_doctor_status": {"healthy": True, "warnings": []},
    }
    result = await _run(brewmaster, monkeypatch, EchoClient(), fixtures)
    assert result.status.value == "error"
    assert "brew not available" in result.error


async def test_coverage_check_names_the_missing_packages(brewmaster, monkeypatch) -> None:
    from evals.coverage import missing_packages

    fixtures = _fixtures(5)
    result = await _run(brewmaster, monkeypatch, EchoClient(), fixtures)
    assert missing_packages(fixtures["list_outdated"], result) == []
    result.findings = [f for f in result.findings if f.metadata.get("package") != "pkg3"]
    assert missing_packages(fixtures["list_outdated"], result) == ["pkg3"]


async def test_the_model_is_given_the_computed_jump(brewmaster, monkeypatch) -> None:
    client = EchoClient()
    await _run(brewmaster, monkeypatch, client, _fixtures(2))
    assert '"jump": "patch"' in client.requests[0]["messages"][0]["content"]
