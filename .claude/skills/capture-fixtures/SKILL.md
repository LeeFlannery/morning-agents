---
name: capture-fixtures
description: Freeze live MCP tool outputs as golden test fixtures for morning-agents eval. Use when asked to capture, refresh, or add golden fixtures, or when an agent's frozen inputs are stale.
---

Golden tests (`evals/test_golden_*.py`, run via `uv run morning-agents eval`) replay frozen MCP tool outputs through a real agent and grade the findings with an LLM judge. Fixtures live in `evals/golden/<agent>/`:

- one JSON file per tool call, shape `{"tool": "<tool_name>", "output": {...}}` . Optional keys: `captured_at` (ISO time with a timezone; `created_at` and `updated_at` in the output shift by the time since then) and `when_arguments_contain` (text that picks this file when the agent calls the tool more than once)
- `criteria.yaml` — the judge's checks, written by hand against the frozen data

## Capture a fixture

Run from the repo root. `capture.py` spawns the server from `SERVER_REGISTRY`, calls the tool once, and writes the fixture:

```bash
# No secrets needed (homebrew-mcp, devenv-mcp):
uv run python .claude/skills/capture-fixtures/capture.py \
  homebrew-mcp list_outdated --out evals/golden/brewmaster/outdated_packages.json

# github-mcp needs the token at spawn — op run must wrap the whole command:
op run --env-file=op.env -- uv run python .claude/skills/capture-fixtures/capture.py \
  github-mcp <tool> '{"arg": "value"}' --out evals/golden/pr_queue/<name>.json
```

Which tools each agent consumes: check the agent's `run()` in `morning_agents/agents/<agent>.py` (e.g. brewmaster uses `list_outdated` + `get_doctor_status` on homebrew-mcp).

## After capturing

1. Review the new JSON. Live data changes, and `criteria.yaml`, `evals/test_frozen_facts.py` and `BAD_REPLIES` in `evals/test_golden_agents.py` name specific packages, versions and PRs. Update all three to match the new frozen data.
2. Validate: `op run --env-file=op.env -- uv run morning-agents eval` (judge needs `ANTHROPIC_API_KEY`).
3. Commit fixture + criteria changes together so the pair stays consistent.

## Gotchas

- Live captures contain your real machine/account state (installed packages, PR titles). Skim before committing; these files are tracked.
- Don't overwrite a fixture to "fix" a failing golden test without checking whether the agent regressed — that's what the test is for.
