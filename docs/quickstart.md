# Quickstart

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [Bun](https://bun.sh/)
- Homebrew

---

## 1. Clone and install dependencies

```bash
git clone https://github.com/LeeFlannery/morning-agents.git
cd morning-agents

# Python deps
uv sync

# TypeScript MCP servers
cd mcp-servers && bun install && cd ..

# GitHub MCP server (Go binary)
brew install github-mcp-server
```

---

## 2. Set your secrets

morning-agents needs `ANTHROPIC_API_KEY`, `GITHUB_TOKEN` and `GITHUB_USERNAME` in its environment. It does not read `.env` by itself.

```bash
cp .env.example .env
# edit .env and fill in the three values
```

[Keys and Secrets](secrets.md) covers where to get each key, and how to use 1Password or another secret manager instead of a file.

---

## 3. Run it

Run from the repo folder, so the MCP servers in `mcp-servers/` can be found:

```bash
uv run --env-file .env morning-agents
```

Progress renders to your terminal. JSON output goes to stdout. Pipe or redirect as needed:

```bash
uv run --env-file .env morning-agents | jq '.summary'
uv run --env-file .env morning-agents > briefing.json
```

If two agents report `401 invalid x-api-key`, see [When a key is rejected](secrets.md#when-a-key-is-rejected).

---

## 4. Optional: install the CLI globally

```bash
uv tool install .
```

This adds `morning-agents` to your PATH. You still run it from the repo folder, with the keys already in your shell:

```bash
set -a; source .env; set +a
morning-agents
```

To update after pulling changes:

```bash
uv tool install . --reinstall
```

The examples below use the short `morning-agents` form. Without the global install, put `uv run --env-file .env` in front.

---

## Common options

```bash
morning-agents --quiet              # titles only, no detail lines
morning-agents --agent brewmaster   # run one agent
morning-agents --json               # JSON output only, no Rich rendering
morning-agents --no-persist         # skip saving to runs/
```

---

## View past runs

```bash
morning-agents history              # list recent runs
morning-agents last                 # re-render the most recent run
morning-agents show brief-2026-03-23-091500
```
