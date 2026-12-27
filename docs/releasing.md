# Releasing

A release is a pull request that sets the version, then a tag on its merge commit. `main` changes only through pull requests, so nothing here pushes to it.

## Where the version lives

`version` in `pyproject.toml` is the source. Versions are plain `MAJOR.MINOR.PATCH`, such as `0.0.5`.

| Place | How it gets the version |
|---|---|
| `VERSION` in `morning_agents/config.py`, saved in each run | read from the installed package |
| `uv.lock` | set by the bump command |
| `mcp-servers/package.json` | set by the bump command, read by both MCP servers |
| `dashboard/package.json` | set by the bump command, read by the dashboard header |

`evals/test_version.py` is a free test that fails when any of these differ, or when `CHANGELOG.md` has no entry for the version.

Saved runs keep the version that wrote them. Nothing compares it, so runs marked 0.1.x from before 0.0.5 still load, show and diff.

## 1. Bump on a branch

Start from an up-to-date `main`:

```bash
git fetch origin
git switch -c release/next --no-track origin/main
```

Then run one of these from the repo folder:

```bash
uv run python scripts/bump_version.py patch   # 0.0.5 to 0.0.6
uv run python scripts/bump_version.py minor   # 0.0.6 to 0.1.0
uv run python scripts/bump_version.py 0.1.0   # an exact, newer version
```

The command updates every copy and moves the Unreleased notes in `CHANGELOG.md` into a dated entry. Finish that entry, then check:

```bash
uv lock --check
uv run pytest -m "not golden and not live"
```

## 2. Open a pull request and merge it

Commit, push the branch, and open a pull request against `main`. Merge it when `tests` and `golden-evals` pass.

## 3. Tag the merge commit and publish

Set the version and the pull request number, then run the rest as is:

```bash
VERSION=0.0.6
PR=123

git fetch origin
SHA=$(gh pr view "$PR" --json mergeCommit --jq .mergeCommit.oid)
git show "$SHA:pyproject.toml" | grep "^version = \"$VERSION\"$"
```

The last line must print the version. If it prints nothing, stop: that commit is not this release.

```bash
git tag -a "v$VERSION" "$SHA" -m "v$VERSION"
git push origin "v$VERSION"
git show "$SHA:CHANGELOG.md" \
  | awk -v v="$VERSION" '/^## /{p = ($2 == v); next} p' \
  | gh release create "v$VERSION" --verify-tag --title "v$VERSION" --notes-file -
```

The release notes are the changelog entry. A published tag stays where it is: fix a bad release with a new patch version.
