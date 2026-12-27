"""Unit tests for morning_agents.skills.semver.classify."""
from __future__ import annotations

import pytest

from morning_agents.skills.semver import classify


@pytest.mark.parametrize(
    ("current", "latest", "expected"),
    [
        ("20.11.0", "22.0.0", "major"),
        ("2.56.1", "2.98.0", "minor"),
        ("1.7.1", "1.7.2", "patch"),
        ("1.2.3", "1.2.3", "current"),
        ("v1.2.3", "1.3.0", "minor"),
        # Short versions are padded: Xcode reports "15.4".
        ("15.4", "16.2", "major"),
        ("27.3", "27.3", "current"),
        # Installed is ahead of latest, e.g. Node 26 vs the latest LTS 24.
        ("26.14.0", "24.20.0", "current"),
        ("2.0.0", "1.9.9", "current"),
        ("1.0.0", "unknown", "unknown"),
        ("1.0.0", "?", "unknown"),
        # Homebrew revision suffixes: a rebuild of the same version is a patch.
        ("2.44.0_1", "2.45.0", "minor"),
        ("26.14.0_2", "26.15.1_2", "minor"),
        ("4.1.1_1", "4.1.1_2", "patch"),
        ("1.5.3", "1.5.3_1", "patch"),
        ("9.1", "9.1_1", "patch"),
        ("4.1.1_2", "4.1.1_2", "current"),
        ("1.0.0", "not_a_version_1", "unknown"),
    ],
)
def test_classify(current: str, latest: str, expected: str) -> None:
    assert classify(current, latest) == expected
