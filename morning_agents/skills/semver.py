from __future__ import annotations

from typing import Literal

import semver

VersionJump = Literal["patch", "minor", "major", "current", "unknown"]


def _parse(version: str) -> tuple[semver.Version, int]:
    """Parse a version into (semver, Homebrew revision).

    Short versions such as "16.2" are padded to "16.2.0". A Homebrew revision
    suffix such as "_2" in "4.1.1_2" is split off: it marks a rebuild of the
    same upstream version.
    """
    text = version.strip().lstrip("v")
    revision = 0
    base, sep, suffix = text.rpartition("_")
    if sep and suffix.isdigit():
        text, revision = base, int(suffix)
    parts = text.split(".")
    if 1 <= len(parts) < 3 and all(p.isdigit() for p in parts):
        text = ".".join(parts + ["0"] * (3 - len(parts)))
    return semver.Version.parse(text), revision


def classify(current: str, latest: str) -> VersionJump:
    """Return the version jump type between two version strings.

    "current" also covers an installed version that is newer than `latest`,
    such as a Node release ahead of the latest LTS. A newer Homebrew revision
    of the same version ("4.1.1_1" → "4.1.1_2") counts as a patch.
    """
    try:
        cur, cur_rev = _parse(current)
        lat, lat_rev = _parse(latest)
    except (ValueError, AttributeError):
        return "unknown"

    if lat == cur:
        return "patch" if lat_rev > cur_rev else "current"
    if lat < cur:
        return "current"
    if lat.major > cur.major:
        return "major"
    if lat.minor > cur.minor:
        return "minor"
    if lat.patch > cur.patch:
        return "patch"
    return "current"
