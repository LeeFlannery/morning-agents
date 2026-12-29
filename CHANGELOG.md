# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions are plain `MAJOR.MINOR.PATCH`. A 0.0.x release may change anything.
From 0.1.0, a minor release may break the CLI, the `BriefingOutput` JSON or the
saved-run format, and a patch release only fixes bugs. Breaking changes are
listed under **Breaking**.

## [Unreleased]

**The big one: ESLint is gone, and Oxlint replaces it.** ESLint could not run
with TypeScript 7 and held the dashboard back. Oxlint can, keeps the
dashboard's lint rules, and takes the place of six packages. ([#40])

### Changed

- The dashboard is linted by Oxlint instead of ESLint and its plugins. The
  rules now live in `dashboard/.oxlintrc.json`. ([#40])
- The dashboard and the MCP servers use TypeScript 7, up from 6 and 5. ([#40])
- Every pull request now type-checks the MCP servers, and lints, type-checks
  and builds the dashboard. Before, a broken dashboard could pass. ([#40])
- `history` lists each run by its ID, ready to pass to `show` and `diff`. ([#41])
- The dashboard's run list shows run IDs too, in place of the time. ([#42])
- The dashboard's dimmest text is lighter, so labels and times are readable.
  ([#42])

### Fixed

- The GitHub server's log lines no longer print above the briefing. A server's
  log now shows only when that server fails. ([#41])
- An agent that finds nothing says so, instead of leaving a bare heading. ([#41])
- Dashboard: agent icons no longer touch the agent names, and failed agents get
  a faint red border instead of a bright white line. ([#42])
- The dashboard starts without a warning from Vite about its config. ([#42])
- Dashboard: comparing two runs always uses the older one as the baseline.
  Before, it went by the order you ticked them. ([#42])
- Dashboard: a comparison marks an agent that went from working to partial as a
  regression, and one that failed both times as "failed in both". ([#42])
- Dashboard: one unreadable file in `runs/` no longer breaks the run list, and a
  missing run says so at once instead of after several seconds. ([#42])
- Dashboard: the run list scrolls in a narrow window, works from the keyboard,
  and a finding's advice can be selected and copied. ([#42])
- "1 finding", not "1 findings", in the terminal and the dashboard. ([#42])
- The golden evals' judge writes its reasoning before its verdict. Before, it
  could explain why a check passed and still record a fail. ([#43])

## [0.0.5] - 2026-12-27

First tagged release. Earlier builds showed 0.1.x labels and were never
released. This is what the project does at this point.

### Added

- `morning-agents`, a Python CLI that runs a morning briefing on macOS. It
  renders a summary to stderr, prints one JSON document to stdout, and saves
  each run in `runs/`. ([#2], [#6])
- Three agents that run in parallel, each backed by an MCP server and Claude:
  Brewmaster for Homebrew packages and `brew doctor` warnings, DevEnv for the
  tool versions your terminal uses, and PR Queue for GitHub pull requests.
  ([#1], [#4], [#5], [#36], [#37])
- Every package, tool and pull request found is reported, even when Claude
  writes nothing about it. Past 20 pull requests per search, PR Queue says how
  many it left out. A failed lookup is an error, never an all-clear.
  ([#33], [#37])
- One-line messages for a missing or rejected key and an unknown run ID.
  ([#37])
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
  those that can change their result. Forks get no API key, so they skip the
  evals. ([#15], [#34])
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
[#33]: https://github.com/LeeFlannery/morning-agents/pull/33
[#34]: https://github.com/LeeFlannery/morning-agents/pull/34
[#36]: https://github.com/LeeFlannery/morning-agents/pull/36
[#37]: https://github.com/LeeFlannery/morning-agents/pull/37
[#40]: https://github.com/LeeFlannery/morning-agents/pull/40
[#41]: https://github.com/LeeFlannery/morning-agents/pull/41
[#42]: https://github.com/LeeFlannery/morning-agents/pull/42
[#43]: https://github.com/LeeFlannery/morning-agents/pull/43
