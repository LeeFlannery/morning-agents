# Evals

The tests are in `evals/`, in three groups. `evals/conftest.py` sorts them so you can run each group alone.

**Free tests** need nothing. They are every test file not named below.

```bash
uv run pytest -m "not golden and not live"
```

**Golden evals** are the `test_golden_*.py` files. They need `ANTHROPIC_API_KEY`.

```bash
uv run --env-file .env pytest -m golden -s
```

**Live tests** inspect a real Mac. They need Homebrew, Bun, `github-mcp-server` and all three [keys](secrets.md). The files are `test_brewmaster.py`, `test_devenv.py`, `test_homebrew_mcp.py`, `test_orchestrator.py` and `test_pr_queue.py`.

```bash
uv run --env-file .env pytest -m live
```

Run them from the repo folder.

## Golden evals

A golden eval runs one real agent against frozen tool output, then asks a second model to grade the findings.

1. **Frozen fixtures.** Each folder in `evals/golden/` holds the tool output for one suite. `MockMCPSession` in `evals/mocks.py` replays it, so no MCP server runs.
2. **The agent runs for real.** It calls Claude with the frozen data and builds `Finding` objects as usual.
3. **The judge grades it.** `evals/judge.py` sends the input, the findings and one criterion at a time to the judge model (`JUDGE_MODEL` in `config.py`, currently Claude Haiku 4.5). The judge records `passed` and its reasoning through a forced tool call.
4. **The score gates.** A suite passes when at least 80% of its checks pass.

There are five suites with 21 checks between them: `brewmaster`, `brewmaster_long`, `devenv`, `pr_queue` and `cross_ref`. `brewmaster_long` is a list of 47 outdated packages. Besides its judged checks, its test file checks in plain Python that every package got a finding and that four sampled packages have the right jump and severity.

The PR Queue suite puts `GITHUB_USERNAME` in the prompt. Its fixture was written for the username `lee`, which is what CI sets.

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

This runs the five suites and prints each check with the judge's reasoning. It skips the plain-Python checks and always exits `0`, so use `pytest -m golden` as the gate. Use `uv run` from the repo folder: the `evals` package is not part of the installed CLI.

## CI checks

`.github/workflows/tests.yml` runs on every pull request.

| Check | Runs | Notes |
|---|---|---|
| `tests` | the free tests | Runs on every pull request, including forks. |
| `golden-evals` | the golden evals | Fails if `ANTHROPIC_API_KEY` is missing. Skipped on pull requests from forks, which get no secrets. |

To make them a gate, add a branch protection rule for `main` that requires both checks. The secret setup is in [Keys and Secret Managers](secrets.md#in-github-actions).

Live tests don't run in CI.

## Comparing runs

`diff` compares two saved runs from `runs/` and flags regressions.

```bash
uv run morning-agents diff brief-2026-03-15-071418
uv run morning-agents diff brief-2026-03-15-071418 --run-b brief-2026-03-16-070201
```

With one ID, the baseline is compared with the most recent run. One flag is critical: an agent that succeeded in the baseline and now fails. The rest are warnings:

- the finding count fell below half the baseline
- `action_needed` findings rose to three times the baseline or more
- the average `detail` length fell below 60% of the baseline
- the DAG stages changed

An agent that is in only one of the two runs is not compared. `diff` exits `1` on a critical flag.

## Schemas stay in step

`evals/test_schemas.py` is a free test that fails when the published [JSON Schemas](contracts.md#json-schemas) drift from the Pydantic models.
