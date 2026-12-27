# Releasing

A release is a pull request that sets the version, then a tag on its merge commit. Pushing the tag publishes the GitHub Release. `main` changes only through pull requests, so nothing here pushes to it.

## Version numbers

The top of [`CHANGELOG.md`](https://github.com/LeeFlannery/morning-agents/blob/main/CHANGELOG.md) says what a minor and a patch release may change. Read it before you pick the next number.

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

The command updates every copy, moves the `[Unreleased]` notes into a dated section, and updates the compare links. If anything fails, it puts every file back as it was. Read that section through, then check:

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

### If the release workflow fails

First check whether the release exists: `gh release view "v$VERSION"`. If it does, there is nothing to redo.

If it does not, open the failed run under Actions and read the error:

- **A temporary failure**, such as a GitHub or network error: re-run the failed job.
- **The tag does not match `pyproject.toml`**: a re-run fails the same way. If the tag has the wrong name, push the correct one on the merge commit. If it is on the wrong commit, ship a new patch version.
- **The workflow or the notes script is broken at that tag**: a re-run uses the same broken files. Fix them in a pull request, then either ship a new patch version or publish this one by hand:

```bash
git show "v$VERSION:CHANGELOG.md" > /tmp/changelog.md
uv run python scripts/release_notes.py "$VERSION" /tmp/changelog.md > /tmp/notes.md
gh release create "v$VERSION" --verify-tag --title "v$VERSION" --notes-file /tmp/notes.md
```

Read `/tmp/notes.md` before the last command.

A published tag stays where it is. Fix a bad release with a new patch version.
