# Changelog

Versions follow `MAJOR.MINOR.PATCH`. Add notes under Unreleased as you work. [Releasing](docs/releasing.md) explains how they become a release.

## Unreleased

## 0.0.5 - 2026-12-26

The first tagged version. Earlier builds showed 0.1.x labels and were never released.

What the project does at this point:

- A Python CLI, `morning-agents`, runs a morning briefing on macOS. It renders a summary to stderr, prints one JSON document to stdout, and saves each run in `runs/`.
- Three agents run in parallel, each backed by an MCP server and Claude: Brewmaster (Homebrew packages), DevEnv (developer tool versions) and PR Queue (GitHub pull requests). A fourth, Cross-Reference, then correlates their findings.
- Two MCP servers, `homebrew-mcp` and `devenv-mcp`, are written in TypeScript and run on Bun. PR Queue uses GitHub's own MCP server.
- `history`, `last` and `diff` show saved runs and flag regressions between them.
- A local web dashboard browses and compares saved runs.
- Output contracts are Pydantic models with published JSON Schemas.
- Free tests and golden evals, scored by an LLM judge, run on every pull request.
- A docs site covers setup, keys, architecture, contracts and adding an agent.
- One command sets the version everywhere, and a test fails if any copy drifts.
