# Quickstart

## Prerequisites

- macOS. The agents inspect Homebrew, Xcode and VS Code.
- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [Bun](https://bun.sh/)
- [Homebrew](https://brew.sh/)
- An Anthropic API key and a GitHub token. [Keys and Secret Managers](secrets.md#get-the-keys) says where to get them.

## 1. Clone and install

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

## 2. Set your keys

morning-agents needs `ANTHROPIC_API_KEY`, `GITHUB_TOKEN` and `GITHUB_USERNAME` in its environment. It does not read `.env` by itself.

```bash
cp .env.example .env
```

Open `.env` and fill in the three values. To keep them in macOS Keychain, 1Password, Bitwarden, Doppler or Vault instead of a file, see [Keys and Secret Managers](secrets.md).

## 3. Run it

Run from the repo folder, so the MCP servers in `mcp-servers/` can be found:

```bash
uv run --env-file .env morning-agents
```

Nothing prints while the agents work. When they finish, the briefing appears in your terminal, followed by the same run as JSON on stdout. To keep only one of them:

```bash
# briefing in the terminal, JSON in a file
uv run --env-file .env morning-agents > briefing.json

# JSON only
uv run --env-file .env morning-agents --json | jq '.summary'
```

The exit code is `1` if any agent reported an error.

### If it fails

| What you see | Cause |
|---|---|
| `ANTHROPIC_API_KEY not set`, or the same for `GITHUB_TOKEN` or `GITHUB_USERNAME` | The variable is missing from the environment. morning-agents does not read `.env` by itself. |
| `401` and `invalid x-api-key` | Anthropic rejected the key. See [When a key is rejected](secrets.md#when-a-key-is-rejected). |
| `MCP servers unavailable` | You are outside the repo folder, or Bun or `github-mcp-server` is not installed. If a server started and then failed, its own log is printed above the briefing. |
| `PARTIAL: Ran without:` on Cross-Reference | The agents it names failed. It used the rest. Fix those agents. |
| `Skipped: dependencies failed` on Cross-Reference | Every other agent failed. Fix those first. |

## 4. Optional: install the CLI globally

```bash
uv tool install .
```

This puts `morning-agents` on your PATH. You still run it from the repo folder, and the keys have to be in your shell first. This loads `.env` into the shell and runs it:

```bash
set -a; source .env; set +a
morning-agents
```

The install is a copy. After pulling changes, refresh it:

```bash
uv tool install . --reinstall
```

## Common options

The rest of the docs write `morning-agents` for short. Without the global install, that means `uv run --env-file .env morning-agents`.

```bash
# titles only, no detail lines
morning-agents --quiet

# run one agent
morning-agents --agent brewmaster

# JSON only
morning-agents --json

# don't save the run to runs/
morning-agents --no-persist
```

## Past runs

Each run is saved as `runs/<run-id>.json`.

```bash
# list recent runs with their IDs
morning-agents history

# show the most recent run again
morning-agents last

# show one run, by an ID from history
morning-agents show brief-2026-03-23-091500
```

Next: [what each agent checks](agents.md), [every command](cli.md), or [adding your own agent](adding-agents.md).
