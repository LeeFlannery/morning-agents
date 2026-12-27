# morning-agents

Python CLI that produces a morning briefing: a DAG orchestrator (`morning_agents/orchestrator/`) runs Claude-backed agents (`morning_agents/agents/`) concurrently over stdio MCP servers — Bun servers in `mcp-servers/`, plus the Go `github-mcp-server` binary. A Vite/React dashboard (`dashboard/`) browses and diffs saved runs from `runs/`.

Source-of-truth mirrors (keep in sync):
- Pydantic contracts `morning_agents/contracts/models.py` ↔ Zod schemas `dashboard/src/schemas.ts`
- The version is set in `pyproject.toml` only. Never edit a copy by hand: run `uv run python scripts/bump_version.py patch|minor|X.Y.Z`. Release steps are in `docs/releasing.md`.

## Commands

- Run briefing: `uv run morning-agents` (also `history`, `last`, `show <id>`, `eval`)
- Fast tests, no secrets (~2s): `uv run pytest -m "not golden and not live" -q`
- Smoke test, no secrets (~15s): `.claude/skills/run-morning-agents/smoke.sh` — run this first after any change
- Integration/golden tests (need keys): `op run --env-file=op.env -- uv run pytest evals/test_brewmaster.py evals/test_devenv.py evals/test_pr_queue.py -v`; golden suite via `uv run morning-agents eval`
- Dashboard: `cd dashboard && bun dev` → http://localhost:5173

## Secrets

No `.env` with real values, ever. Prefix anything needing keys with `op run --env-file=op.env --`. Required: `ANTHROPIC_API_KEY`; the PR Queue agent also needs `GITHUB_TOKEN` + `GITHUB_USERNAME`.

## Gotchas

Full list in `.claude/skills/run-morning-agents/SKILL.md`. Highlights:
- `config.py` bakes `GITHUB_TOKEN` into the github-mcp-server params at import time, so the `op run` wrapper must be on the outer command, not added after spawn.
- Dashboard port 5173 can clash with stale dev servers.

## Git

- `main` changes only through a pull request. Never commit on `main`, push to it, or merge into it locally.
- Start work with `git fetch origin && git switch -c <type>/<slug> origin/main`.
- GitHub enforces this, admins included: the `tests` and `golden-evals` checks must pass on a branch that is up to date with `main`.
- For the "add commit push merge prune" ritual, the merge step is: open a PR, wait for the checks, merge the PR on GitHub, then fetch and prune.

## Conventions

- `.claude/skills/` and `.claude/agents/` are tracked; `.claude/agent-memory/`, `settings.local.json`, and `*LOCAL*` notes are gitignored.
- No emoji in docs or prose (agent `display_name` emoji in the TUI are the exception).
- Golden fixtures live in `evals/golden/<agent>/` as `{"tool", "output"}` JSON plus `criteria.yaml`; capture new ones with the `capture-fixtures` skill.
- Per-agent model selection in `config.py`: Haiku for cheap checks (Brewmaster, DevEnv), Sonnet for PR Queue. Cross-Reference is plain Python and calls no model.
