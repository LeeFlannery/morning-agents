# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions are plain `MAJOR.MINOR.PATCH`. A 0.0.x release may change anything.
From 0.1.0, a minor release may break the CLI, the `BriefingOutput` JSON or the
saved-run format, and a patch release only fixes bugs. Breaking changes are
listed under **Breaking**.

## [Unreleased]

## [0.0.5] - 2026-12-26

First tagged release. Earlier builds showed 0.1.x labels and were never
released. This is what the project does at this point.

### Added

- `morning-agents`, a Python CLI that runs a morning briefing on macOS. It
  renders a summary to stderr, prints one JSON document to stdout, and saves
  each run in `runs/`. ([#2], [#6])
- Three agents that run in parallel, each backed by an MCP server and Claude:
  Brewmaster for Homebrew packages, DevEnv for developer tool versions, and PR
  Queue for GitHub pull requests. ([#1], [#4], [#5])
- Cross-Reference, an agent that runs after the others and correlates their
  findings. If one of them fails, it runs on the rest and is marked `partial`.
  ([#21])
- `homebrew-mcp` and `devenv-mcp`, two MCP servers in TypeScript on Bun. PR
  Queue uses GitHub's own MCP server. ([#1], [#4], [#5])
- `history`, `last` and `show` commands to list and read saved runs. ([#6])
- A `diff` command that flags regressions between two saved runs.
- A local web dashboard to browse and compare saved runs. ([#10])
- Output contracts as Pydantic models, with published JSON Schemas. ([#14])
- Golden evals, which run the real agents on frozen tool output and have an LLM
  judge grade the advice they write. The `eval` command runs them all.
- CI that runs the free tests on every pull request, and the golden evals on
  every pull request except those from forks, which get no API key. ([#15])
- A docs site covering setup, keys, architecture, contracts and adding an
  agent. ([#6], [#17], [#19])
- A release routine: `pyproject.toml` sets the version, one command updates the
  copies, a test fails if any copy drifts, and pushing a version tag publishes a
  GitHub Release with notes from this file. ([#30])

[Unreleased]: https://github.com/LeeFlannery/morning-agents/compare/v0.0.5...HEAD
[0.0.5]: https://github.com/LeeFlannery/morning-agents/releases/tag/v0.0.5
[#1]: https://github.com/LeeFlannery/morning-agents/pull/1
[#2]: https://github.com/LeeFlannery/morning-agents/pull/2
[#4]: https://github.com/LeeFlannery/morning-agents/pull/4
[#5]: https://github.com/LeeFlannery/morning-agents/pull/5
[#6]: https://github.com/LeeFlannery/morning-agents/pull/6
[#10]: https://github.com/LeeFlannery/morning-agents/pull/10
[#14]: https://github.com/LeeFlannery/morning-agents/pull/14
[#15]: https://github.com/LeeFlannery/morning-agents/pull/15
[#17]: https://github.com/LeeFlannery/morning-agents/pull/17
[#19]: https://github.com/LeeFlannery/morning-agents/pull/19
[#21]: https://github.com/LeeFlannery/morning-agents/issues/21
[#30]: https://github.com/LeeFlannery/morning-agents/pull/30
