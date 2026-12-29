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

A golden eval runs one real agent against frozen tool output, then asks a Claude judge to grade what Claude wrote.

The agents' code decides the facts: versions, jumps, severities, which pull requests are yours. Those need no judge, so `evals/test_frozen_facts.py` checks them for free on the same fixtures, with a Claude reply that says nothing. The judge grades only the advice.

1. **Frozen fixtures.** Each folder in `evals/golden/` holds the tool output for one suite. `MockMCPSession` in `evals/mocks.py` replays it, so no MCP server runs.
2. **The agent runs for real.** It calls Claude with the frozen data and builds `Finding` objects as usual.
3. **The judge grades it.** `evals/judge.py` sends the input, the findings and one criterion at a time to the judge model (`JUDGE_MODEL` in `config.py`, currently Claude Haiku 4.5). The judge writes its reasoning first, then records `passed` through a forced tool call.
4. **Every check has to pass.** A failed check goes to the judge twice more, and is overturned only if both disagree with the first verdict.

| Suite | Checks |
|---|---|
| `brewmaster` | 4 judged |
| `devenv` | 3 judged |
| `pr_queue` | 4 judged |
| `brewmaster_long` | None judged. Plain Python checks that each of the 47 packages got a finding with advice in it. |

In the judged suites, plain Python also checks that Claude wrote something for every finding.

**The judge is tested too.** `test_judge_fails_bad_advice` gives it replies that break every criterion, such as a made-up CI failure. It has to fail all of them.

The suites are defined in `evals/suites.py`, which both pytest and the CLI use. Two things about the fixtures:

- **Dates move.** When a fixture has `captured_at`, its `created_at` and `updated_at` values shift by the time since then. A pull request frozen at 5 days old stays 5 days old.
- **One file per search.** PR Queue calls the same tool twice. `when_arguments_contain` says which call a file answers, and a call that matches no file fails the test.

The PR Queue fixtures were written for the username `lee`, which `evals/suites.py` sets.

Criteria live next to the fixtures in `criteria.yaml`:

```yaml
agent: devenv
description: "DevEnv's written advice fits each tool"

checks:
  - id: "python-is-more-than-a-patch"
    description: "The detail on Python (3.11.8 → 3.13.2) treats this as more than a patch. Fail if it is empty, calls it a patch, or says Python is current."
    finding_match:
      metadata_tool_id: "python"
```

`description` is shown to the judge as written, so say what should fail as well as what should pass. An optional `finding_match` narrows which findings the check is about.

### From the CLI

```bash
uv run --env-file .env morning-agents eval
```

This runs the four suites and prints each check with the judge's reasoning. It does not test the judge, and it always exits `0`, so use `pytest -m golden` as the gate. Use `uv run` from the repo folder: the `evals` package is not part of the installed CLI.

## CI checks

`.github/workflows/tests.yml` runs on every pull request.

| Check | Runs | Notes |
|---|---|---|
| `tests` | the free tests, and `bun test` for the MCP servers | Runs on every pull request, including forks. |
| `golden-evals` | the golden evals | Fails if `ANTHROPIC_API_KEY` is missing. Skipped on pull requests from forks, which get no secrets. |

`golden-evals` calls Claude, so it passes without running the evals when a pull request changes only files they never use: `dashboard/`, `docs/`, `mcp-servers/`, `.claude/`, Markdown files in the repo root, `mkdocs.yml` and `.github/dependabot.yml`. Any other change runs them. The list is in the workflow's "See if the evals are needed" step.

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
