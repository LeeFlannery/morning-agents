"""Set the project version everywhere and start its changelog entry.

    uv run python scripts/bump_version.py patch
    uv run python scripts/bump_version.py minor
    uv run python scripts/bump_version.py 0.1.0

pyproject.toml holds the version. This updates the copies that cannot read it.
If anything fails, it puts every file back as it was.
It edits files only: it never commits, tags or pushes.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_JSONS = ("mcp-servers/package.json", "dashboard/package.json")
FILES = ("pyproject.toml", "uv.lock", *PACKAGE_JSONS, "CHANGELOG.md")
UNRELEASED = "## [Unreleased]\n"
REPO_URL = "https://github.com/LeeFlannery/morning-agents"


def parse(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}", version):
        raise ValueError(f"{version!r} is not a plain X.Y.Z version")
    return tuple(int(part) for part in version.split("."))


def next_version(current: str, bump: str) -> str:
    major, minor, patch = parse(current)
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if parse(bump) <= (major, minor, patch):
        raise ValueError(f"{bump} is not newer than {current}")
    return bump


def read_versions(root: Path = ROOT) -> dict[str, str]:
    """Every file that records the version, and the version it records."""
    lock = tomllib.loads((root / "uv.lock").read_text())
    versions = {
        "pyproject.toml": tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"],
        "uv.lock": next(p["version"] for p in lock["package"] if p["name"] == "morning-agents"),
    }
    for name in PACKAGE_JSONS:
        versions[name] = json.loads((root / name).read_text())["version"]
    return versions


def set_package_version(text: str, version: str) -> str:
    """Change only the version line, so the rest of the file keeps its formatting."""
    text, count = re.subn(r'^(  "version": ")[^"]*"', rf'\g<1>{version}"', text, count=1, flags=re.M)
    if not count:
        raise ValueError("no version line in package.json")
    return text


def start_entry(changelog: str, current: str, version: str, date: str) -> str:
    """Move what is under Unreleased into a new entry, and update the compare links."""
    link = f"[Unreleased]: {REPO_URL}/compare/v{current}...HEAD\n"
    for expected in (UNRELEASED, link):
        if changelog.count(expected) != 1:
            raise ValueError(f"CHANGELOG.md needs exactly one line: {expected.strip()}")
    return changelog.replace(UNRELEASED, f"{UNRELEASED}\n## [{version}] - {date}\n").replace(
        link,
        f"[Unreleased]: {REPO_URL}/compare/v{version}...HEAD\n"
        f"[{version}]: {REPO_URL}/compare/v{current}...v{version}\n",
    )


def bump(change: str, root: Path = ROOT) -> str:
    """Update every file, or none: any failure puts back what was there before."""
    current = read_versions(root)["pyproject.toml"]
    version = next_version(current, change)
    before = {root / name: (root / name).read_bytes() for name in FILES}
    try:
        # Writes pyproject.toml and uv.lock. It can fail after changing the first.
        subprocess.run(["uv", "version", version, "--no-sync"], cwd=root, check=True)
        for name in PACKAGE_JSONS:
            path = root / name
            path.write_text(set_package_version(path.read_text(), version))
        changelog = root / "CHANGELOG.md"
        today = datetime.date.today().isoformat()
        changelog.write_text(start_entry(changelog.read_text(), current, version, today))
    except BaseException:  # Ctrl-C too
        for path, content in before.items():
            if path.read_bytes() != content:
                path.write_bytes(content)
        raise
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description="Set the project version everywhere.")
    parser.add_argument("bump", help="patch, minor, or an exact version such as 0.1.0")
    args = parser.parse_args()
    try:
        version = bump(args.bump)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"bump_version: {error}\nEvery file is as it was before this run.")
    print(f"Now finish the {version} entry in CHANGELOG.md. The tests fail while it is empty.")


if __name__ == "__main__":
    main()
