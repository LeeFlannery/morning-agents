# Evals

morning-agents has three kinds of tests, all in `evals/`. `evals/conftest.py` sorts them so you can run each group alone.

| Group | Files | Needs | Run with |
|---|---|---|---|
| Free tests | everything not listed below | nothing | `uv run pytest -m "not golden and not live"` |
| Golden evals | `test_golden_*.py` | `ANTHROPIC_API_KEY` | `uv run pytest -m golden -s` |
| Live tests | `test_brewmaster.py`, `test_devenv.py`, `test_homebrew_mcp.py`, `test_orchestrator.py`, `test_pr_queue.py` | a Mac with Homebrew, Bun, `github-mcp-server` and all three [keys](secrets.md) | `uv run pytest -m live` |

Run them from the repo folder. To pass keys from a `.env` file, use `uv run --env-file .env pytest -m golden -s`.

---

## Golden evals

A golden eval runs one real agent against frozen tool output, then asks a second model to grade the findings.

1. **Frozen fixtures.** `evals/golden/<agent>/*.json` holds recorded MCP tool results. `MockMCPSession` in `evals/mocks.py` replays them, so no MCP server runs.
2. **The agent runs for real.** It calls Claude with the frozen data and builds `Finding` objects as usual.
3. **The judge grades it.** `evals/judge.py` sends the input, the findings and one criterion at a time to the judge model (`JUDGE_MODEL` in `config.py`). The judge records `passed` and its reasoning through a forced tool call.
4. **The score gates.** An agent passes when at least 80% of its checks pass.

Criteria live next to the fixtures in `criteria.yaml`:

```yaml
agent: devenv
description: "DevEnv correctly classifies dev tool version freshness"

checks:
  - id: "node-major"
    description: "Node 20 → 22 is a major upgrade and should be action_needed"
    expected:
      finding_mentions: ["node", "Node"]
      severity: "action_needed"
```

`description` and `expected` are shown to the judge as written. An optional `finding_match` narrows which findings the check is about.

### From the CLI

```bash
uv run --env-file .env morning-agents eval
```

This runs the same four suites and prints each check with the judge's reasoning. Use `uv run` from the repo folder: the `evals` package is not part of the installed CLI.

---

## CI checks

`.github/workflows/tests.yml` runs on every pull request.

| Check | Runs | Notes |
|---|---|---|
| `tests` | the free tests | Runs on every pull request, including forks. |
| `golden-evals` | the golden evals | Fails if `ANTHROPIC_API_KEY` is missing. Skipped on pull requests from forks, which get no secrets. |

To make them a gate, add a branch protection rule for `main` that requires both checks. The secret setup is in [Keys and Secrets](secrets.md#in-github-actions).

Live tests don't run in CI. They inspect a real Mac.

---

## Comparing runs

`diff` compares two saved runs from `runs/` and flags regressions.

```bash
uv run morning-agents diff brief-2026-03-15-071418
uv run morning-agents diff brief-2026-03-15-071418 --run-b brief-2026-03-16-070201
```

With one ID, the baseline is compared with the most recent run. It flags an agent that succeeded before and now fails (critical), a drop in finding count, severity or detail, and a change in DAG stages (warnings). It exits non-zero on any critical flag.

---

## Schemas stay in step

`evals/test_schemas.py` is a free test that fails when the published [JSON Schemas](contracts.md#json-schemas) drift from the Pydantic models.
