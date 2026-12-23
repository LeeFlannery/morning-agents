from __future__ import annotations

from typing import Literal

import semver

VersionJump = Literal["patch", "minor", "major", "current", "unknown"]


def _parse(version: str) -> semver.Version:
    """Parse a version, padding short ones such as "16.2" to "16.2.0"."""
    text = version.strip().lstrip("v")
    parts = text.split(".")
    if 1 <= len(parts) < 3 and all(p.isdigit() for p in parts):
        text = ".".join(parts + ["0"] * (3 - len(parts)))
    return semver.Version.parse(text)


def classify(current: str, latest: str) -> VersionJump:
    """Return the version jump type between two version strings.

    "current" also covers an installed version that is newer than `latest`,
    such as a Node release ahead of the latest LTS.
    """
    try:
        cur = _parse(current)
        lat = _parse(latest)
    except (ValueError, AttributeError):
        return "unknown"

    if lat <= cur:
        return "current"
    if lat.major > cur.major:
        return "major"
    if lat.minor > cur.minor:
        return "minor"
    if lat.patch > cur.patch:
        return "patch"
    return "current"
