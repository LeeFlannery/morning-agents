---
name: run-morning-agents
description: Build, run, and drive morning-agents. Use when asked to start or run the briefing CLI, run its tests, launch or screenshot the dashboard, or verify a change works in the running app.
---

A Python CLI (`morning-agents`) that orchestrates Claude-backed agents over stdio MCP servers, plus a Vite/React dashboard for browsing saved runs. Drive it via `.claude/skills/run-morning-agents/smoke.sh` (full no-secrets smoke: tests, CLI, MCP spawn, dashboard API), and via Playwright browser tools against `http://localhost:5173` for the dashboard UI.

All paths are relative to the repo root. Everything below was verified on macOS.

## Prerequisites

Already installed on this machine: `uv`, `bun`, `op` (1Password CLI), and `github-mcp-server` (`brew install github-mcp-server`). No `.env` file exists; secrets come from 1Password via `op.env`.

## Setup

```bash
uv sync
(cd mcp-servers && bun install)
(cd dashboard && bun install)
```

`uv run` auto-syncs, so `uv sync` is rarely needed explicitly.

## Run (agent path)

The smoke driver is the first thing to run after any change:

```bash
.claude/skills/run-morning-agents/smoke.sh
```

It runs the no-secrets unit tests, exercises `morning-agents history`, spawns the real `devenv-mcp` Bun server through the orchestrator (one agent, `--no-persist`), then boots the dashboard on port 5199, checks `/api/runs` returns JSON and the index page serves. Ends with `SMOKE PASS`. Takes ~15s. Without `ANTHROPIC_API_KEY` the devenv agent reports `status: error` ("Could not resolve authentication method"); that still proves the DAG executor, ServerManager, and stdio handshake work, and the script treats it as pass.

### CLI read paths (no secrets, instant)

```bash
uv run morning-agents history
uv run morning-agents last
uv run morning-agents show <run-id>          # run-id like brief-2026-04-07-235710
uv run morning-agents diff <run-id> --run-b <run-id>   # exits 1 on critical regression
```

Run IDs come from `ls runs/`. Rich output goes to stderr, JSON to stdout, so pipe stdout to `jq` freely.

### Dashboard UI (browser-driven)

```bash
cd dashboard && bun dev    # Vite on http://localhost:5173, Ctrl-C to stop
```

Then drive it with the Playwright browser tools (navigate, snapshot, screenshot). Pages that render real data:

| URL | page |
|---|---|
| `/` | run history table, rows are clickable |
| `/run/<run-id>` | agent cards, findings, severity badges, DAG |
| `/diff?a=<run-id>&b=<run-id>` | summary deltas + per-agent comparison |

`/api/runs` (manifest) and `/api/runs/<file>.json` are served by `vite-plugin-runs.ts` straight from `runs/`; there is no separate backend. `curl -s http://localhost:5173/api/runs` is the quickest health check.

### Live briefing run (needs secrets)

Requires a signed-in 1Password session. Not verifiable headless; this is the human path:

```bash
op run --env-file=op.env -- uv run morning-agents
```

A real run costs Anthropic API calls and writes to `runs/`. Add `--no-persist` and `-a devenv` to keep a test run cheap. `morning-agents eval` (golden suite) also needs `ANTHROPIC_API_KEY`.

## Test

```bash
uv run pytest evals/test_persistence.py evals/test_cross_reference.py \
  evals/test_time_context.py evals/test_dag_executor.py evals/test_regression.py -q
```

32 passed in under a second. Do not run bare `uv run pytest evals/` without keys; the integration tests (`test_brewmaster.py`, `test_devenv.py`, `test_pr_queue.py`) need `ANTHROPIC_API_KEY` + `GITHUB_TOKEN`.

## Gotchas

- **`morning-agents` exits 1 whenever any agent errors**, including the expected no-API-key error. In scripts with `set -e`, wrap it in `|| true` (smoke.sh does).
- **`github-mcp-server` needs `GITHUB_TOKEN` at spawn time, not call time.** Without it the Go binary prints `GITHUB_PERSONAL_ACCESS_TOKEN not set` and exits, ServerManager logs `failed to start 'github-mcp': Connection closed`, and `pr_queue` errors with `MCP servers unavailable: github-mcp`. The Bun servers (`homebrew-mcp`, `devenv-mcp`) spawn fine without any secrets; only the Claude call inside the agent fails.
- **Port 5173 may already be in use** if a dev server is running; smoke.sh uses 5199 with `--strictPort` to avoid the clash.
- **zsh eats `===`** in inline `echo ===` separators (`=cmd` filename expansion). Quote it.
- **runs/ is gitignored** and the dashboard reads it live; an empty `runs/` gives an empty but working dashboard.
- **`.claude/skills/` and `.claude/agents/` are tracked**; `settings.local.json`, `agent-memory/`, and scratch files under `.claude/` stay gitignored.

## Troubleshooting

- **`[ERROR] account is not signed in` from `op`**: 1Password CLI session expired. `op signin` interactively (cannot be done by an agent), then retry `op run ...`.
- **Agent `status: error` with `Could not resolve authentication method. Expected either api_key or auth_token...`**: no `ANTHROPIC_API_KEY` in env. Expected without `op run`; the orchestrator and MCP servers still ran fine.
- **`pr_queue` errors `MCP servers unavailable: github-mcp`**: no `GITHUB_TOKEN` in env, so the Go server died at startup. Run under `op run --env-file=op.env -- ...` or test with `-a devenv` / `-a brewmaster` instead.
