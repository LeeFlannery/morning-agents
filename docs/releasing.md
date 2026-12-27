# Releasing

A release is a pull request that sets the version, then a tag on its merge commit. Pushing the tag publishes the GitHub Release. `main` changes only through pull requests, so nothing here pushes to it.

## Version numbers

Versions are plain `MAJOR.MINOR.PATCH`, such as `0.0.5`.

- **0.0.x** may change anything.
- **From 0.1.0**, a minor release may break the CLI, the `BriefingOutput` JSON or the saved-run format. A patch release only fixes bugs.
- Breaking changes go under **Breaking** in `CHANGELOG.md`.

## Where the version lives

`version` in `pyproject.toml` is the only place it is set.

| Place | How it gets the version |
|---|---|
| `VERSION` in `morning_agents/config.py`, saved in each run | read from the installed package |
| `uv.lock` | set by the bump command |
| `mcp-servers/package.json` | set by the bump command, read by both MCP servers |
| `dashboard/package.json` | set by the bump command, read by the dashboard header |

Two free tests guard this. `evals/test_version.py` fails when any of these differ. `evals/test_release_notes.py` fails when `CHANGELOG.md` has no notes for the version.

Saved runs keep the version that wrote them. Nothing compares it, so runs marked 0.1.x from before 0.0.5 still load, show and diff.

## Between releases

Add each notable change under `[Unreleased]` in `CHANGELOG.md`, grouped as Breaking, Added, Changed, Fixed or Security, with a link to its pull request.

## 1. Bump on a release branch

```bash
git fetch origin
git switch -c release/0.0.6 --no-track origin/main
```

Then run one of these from the repo folder:

```bash
uv run python scripts/bump_version.py patch   # 0.0.5 to 0.0.6
uv run python scripts/bump_version.py minor   # 0.0.6 to 0.1.0
uv run python scripts/bump_version.py 0.1.0   # an exact, newer version
```

The command updates every copy, moves the `[Unreleased]` notes into a dated section, and updates the compare links. Read that section through, then check:

```bash
uv lock --check
uv run pytest -m "not golden and not live"
uv run python scripts/release_notes.py 0.0.6   # the notes as they will be published
```

## 2. Open a pull request and merge it

Commit as `release: 0.0.6`, push the branch, and open a pull request against `main`. Merge it when `tests` and `golden-evals` pass.

## 3. Tag the merge commit

Set the version and the pull request number, then run the rest as is:

```bash
VERSION=0.0.6
PR=123

git fetch origin
SHA=$(gh pr view "$PR" --json mergeCommit --jq .mergeCommit.oid)
git tag -a "v$VERSION" "$SHA" -m "v$VERSION"
git push origin "v$VERSION"
```

`.github/workflows/release.yml` checks that the tag matches `pyproject.toml`, then publishes a GitHub Release with that version's changelog section.

The release has no wheel or sdist. The wheel holds only the Python package, and the CLI also needs the MCP servers in `mcp-servers/`, so run it from a clone of the repo.

A published tag stays where it is. Fix a bad release with a new patch version.
