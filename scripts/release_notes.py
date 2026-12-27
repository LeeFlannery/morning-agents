"""Print the release notes for one version from CHANGELOG.md.

Usage: python scripts/release_notes.py VERSION [CHANGELOG]

VERSION may carry a leading "v" (v0.2.0 and 0.2.0 both work). The notes are
the body of the "## [VERSION]" section, followed by the reference-style link
definitions that body uses, so links like [#3] still work on the Release page.
Exits non-zero, with a message on stderr, if the section is missing or empty.
Standard library only, so the release workflow can run it without installing
anything.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HEADING = re.compile(r"^## \[(?P<name>[^\]]+)\]")
LINK_DEF = re.compile(r"^\[(?P<label>[^\]]+)\]:\s+\S+")
LINK_USE = re.compile(r"\[(?P<label>[^\]]+)\](?![(:])")
BLOCK_START = re.compile(r"^(#|[-*+] |>|\||\d+\. )")


class NotesError(Exception):
    pass


def unwrap(lines: list[str]) -> list[str]:
    """Join hard-wrapped lines. GitHub renders a single newline in a Release
    body as a line break, so a wrapped CHANGELOG paragraph would look ragged."""
    out: list[str] = []
    in_fence = False
    for line in lines:
        text = line.strip()
        if text.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        prev = out[-1].strip() if out else ""
        joinable = (
            not in_fence
            and text
            and not BLOCK_START.match(text)
            and prev
            and not prev.startswith(("#", "|", "```"))
        )
        if joinable:
            out[-1] = out[-1].rstrip() + " " + text
        else:
            out.append(line)
    return out


def section(changelog: str, version: str) -> str:
    """Return the notes for `version`, with the link definitions they use."""
    version = version.removeprefix("v")
    lines = changelog.splitlines()
    body: list[str] | None = None
    for line in lines:
        m = HEADING.match(line)
        if m:
            if body is not None:
                break
            if m["name"] == version:
                body = []
            continue
        if body is not None:
            body.append(line)
    if body is None:
        raise NotesError(f"CHANGELOG has no '## [{version}]' section")

    # Link definitions at the end of the file are not part of any section.
    defs = {m["label"]: line for line in lines if (m := LINK_DEF.match(line))}
    body = [line for line in body if not LINK_DEF.match(line)]
    text = "\n".join(unwrap(body)).strip()
    if not text:
        raise NotesError(f"CHANGELOG section '## [{version}]' is empty")

    used = dict.fromkeys(m["label"] for m in LINK_USE.finditer(text))
    links = [defs[label] for label in used if label in defs]
    return text + ("\n\n" + "\n".join(links) if links else "") + "\n"


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    path = Path(argv[2] if len(argv) == 3 else "CHANGELOG.md")
    try:
        sys.stdout.write(section(path.read_text(encoding="utf-8"), argv[1]))
    except (OSError, NotesError) as e:
        print(f"release_notes: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
