# morning-agents

Python CLI that produces a morning briefing: a DAG orchestrator (`morning_agents/orchestrator/`) runs Claude-backed agents (`morning_agents/agents/`) concurrently over stdio MCP servers — Bun servers in `mcp-servers/`, plus the Go `github-mcp-server` binary. A Vite/React dashboard (`dashboard/`) browses and diffs saved runs from `runs/`.

Source-of-truth mirrors (keep in sync):
- Pydantic contracts `morning_agents/contracts/models.py` ↔ Zod schemas `dashboard/src/schemas.ts`
- `VERSION` in `morning_agents/config.py` ↔ badge in `dashboard/src/components/Shell.tsx`

## Commands

- Run briefing: `uv run morning-agents` (also `history`, `last`, `show <id>`, `eval`)
- Fast tests, no secrets (~1s): `uv run pytest evals/test_persistence.py evals/test_cross_reference.py evals/test_time_context.py evals/test_dag_executor.py evals/test_regression.py -q`
- Smoke test, no secrets (~15s): `.claude/skills/run-morning-agents/smoke.sh` — run this first after any change
- Integration/golden tests (need keys): `op run --env-file=op.env -- uv run pytest evals/test_brewmaster.py evals/test_devenv.py evals/test_pr_queue.py -v`; golden suite via `uv run morning-agents eval`
- Dashboard: `cd dashboard && bun dev` → http://localhost:5173

## Secrets

No `.env` with real values, ever. Prefix anything needing keys with `op run --env-file=op.env --`. Required: `ANTHROPIC_API_KEY`; the PR Queue agent also needs `GITHUB_TOKEN` + `GITHUB_USERNAME`.

## Gotchas

Full list in `.claude/skills/run-morning-agents/SKILL.md`. Highlights:
- `config.py` bakes `GITHUB_TOKEN` into the github-mcp-server params at import time, so the `op run` wrapper must be on the outer command, not added after spawn.
- Dashboard port 5173 can clash with stale dev servers.

## Conventions

- `.claude/skills/` and `.claude/agents/` are tracked; `.claude/agent-memory/`, `settings.local.json`, and `*LOCAL*` notes are gitignored.
- No emoji in docs or prose (agent `display_name` emoji in the TUI are the exception).
- Golden fixtures live in `evals/golden/<agent>/` as `{"tool", "output"}` JSON plus `criteria.yaml`; capture new ones with the `capture-fixtures` skill.
- Per-agent model selection in `config.py`: Haiku for cheap checks (Brewmaster, DevEnv), Sonnet for reasoning agents (PR Queue, CrossRef).
