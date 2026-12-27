"""The version lives in pyproject.toml. These fail when any copy of it drifts."""
import re

import pytest

from morning_agents.config import VERSION
from scripts.bump_version import ROOT, next_version, parse, read_versions, set_package_version, start_entry


def test_every_copy_matches_pyproject() -> None:
    versions = {**read_versions(), "morning_agents.config.VERSION": VERSION}
    expected = versions["pyproject.toml"]
    parse(expected)
    drifted = {place: v for place, v in versions.items() if v != expected}
    assert not drifted, f"pyproject.toml says {expected}"


def test_changelog_has_an_entry_for_this_version() -> None:
    sections = re.split(r"^## ", (ROOT / "CHANGELOG.md").read_text(), flags=re.M)[1:]
    assert sections[0].startswith("Unreleased\n")
    heading, _, body = sections[1].partition("\n")
    assert heading.split(" - ")[0] == VERSION
    assert body.strip(), f"write the {VERSION} entry in CHANGELOG.md"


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


def test_start_entry_moves_unreleased_notes() -> None:
    before = "# Changelog\n\n## Unreleased\n\n- New thing.\n\n## 0.0.1 - 2026-01-01\n"
    assert start_entry(before, "0.0.2", "2026-01-02") == (
        "# Changelog\n\n## Unreleased\n\n## 0.0.2 - 2026-01-02\n\n- New thing.\n\n## 0.0.1 - 2026-01-01\n"
    )
