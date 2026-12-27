"""The version lives in pyproject.toml. These fail when any copy of it drifts."""
import subprocess
from pathlib import Path

import pytest

from morning_agents.config import VERSION
from scripts.bump_version import (
    FILES,
    REPO_URL,
    ROOT,
    bump,
    next_version,
    parse,
    read_versions,
    set_package_version,
    start_entry,
)


def test_every_copy_matches_pyproject() -> None:
    versions = {**read_versions(), "morning_agents.config.VERSION": VERSION}
    expected = versions["pyproject.toml"]
    parse(expected)
    drifted = {place: v for place, v in versions.items() if v != expected}
    assert not drifted, f"pyproject.toml says {expected}"


@pytest.mark.parametrize(
    ("bump", "expected"),
    [("patch", "0.0.10"), ("minor", "0.1.0"), ("0.2.3", "0.2.3")],
)
def test_next_version(bump: str, expected: str) -> None:
    assert next_version("0.0.9", bump) == expected


@pytest.mark.parametrize("bump", ["0.1.002", "v0.1.0", "0.1", "0.1.0-rc1", "0.0.9", "0.0.8", "major"])
def test_next_version_rejects(bump: str) -> None:
    with pytest.raises(ValueError):
        next_version("0.0.9", bump)


def test_set_package_version_changes_only_that_line() -> None:
    before = '{\n  "name": "x",\n  "version": "0.0.1",\n  "dependencies": {"y": "0.0.1"}\n}\n'
    assert set_package_version(before, "0.0.2") == before.replace('"version": "0.0.1"', '"version": "0.0.2"')


def test_start_entry_moves_unreleased_notes_and_links() -> None:
    before = (
        "## [Unreleased]\n\n- New thing.\n\n## [0.0.1] - 2026-01-01\n\n"
        f"[Unreleased]: {REPO_URL}/compare/v0.0.1...HEAD\n[0.0.1]: {REPO_URL}/releases/tag/v0.0.1\n"
    )
    assert start_entry(before, "0.0.1", "0.0.2", "2026-01-02") == (
        "## [Unreleased]\n\n## [0.0.2] - 2026-01-02\n\n- New thing.\n\n## [0.0.1] - 2026-01-01\n\n"
        f"[Unreleased]: {REPO_URL}/compare/v0.0.2...HEAD\n"
        f"[0.0.2]: {REPO_URL}/compare/v0.0.1...v0.0.2\n[0.0.1]: {REPO_URL}/releases/tag/v0.0.1\n"
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A copy of the files the bump touches, with an edit that is not committed."""
    for name in FILES:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes((ROOT / name).read_bytes())
    with (tmp_path / "pyproject.toml").open("a") as f:
        f.write("\n# an uncommitted edit\n")
    return tmp_path


def fake_uv(root: Path, monkeypatch: pytest.MonkeyPatch, *, fails: bool) -> None:
    """Stand in for `uv version`, which can fail after it has changed pyproject.toml."""

    def run(command: list[str], **_: object) -> None:
        for name in ("pyproject.toml", "uv.lock"):
            path = root / name
            path.write_text(path.read_text().replace(f'version = "{VERSION}"', f'version = "{command[2]}"'))
            if fails:
                raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", run)


def test_bump_updates_every_copy(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_uv(project, monkeypatch, fails=False)
    version = bump("patch", project)
    assert version == next_version(VERSION, "patch")
    assert set(read_versions(project).values()) == {version}
    assert f"## [{version}] - " in (project / "CHANGELOG.md").read_text()
    assert "# an uncommitted edit" in (project / "pyproject.toml").read_text()


@pytest.mark.parametrize("failure", ["uv", "package.json", "changelog"])
def test_failed_bump_restores_every_file(project: Path, monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    fake_uv(project, monkeypatch, fails=failure == "uv")
    if failure == "package.json":
        (project / "dashboard/package.json").chmod(0o444)
    if failure == "changelog":
        (project / "CHANGELOG.md").write_text("# Changelog\n")
    before = {name: (project / name).read_bytes() for name in FILES}

    with pytest.raises((OSError, ValueError, subprocess.CalledProcessError)):
        bump("patch", project)

    assert {name: (project / name).read_bytes() for name in FILES} == before
