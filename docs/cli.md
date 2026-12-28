# CLI Reference

Run every command from the repo folder. The MCP servers are started from `mcp-servers/` and runs are saved to `runs/`, both relative to the current directory. From anywhere else, Brewmaster and DevEnv report `MCP servers unavailable`.

This page writes `morning-agents` for short. Which form you type depends on how you set up:

| Setup | Command |
|---|---|
| Keys in `.env` | `uv run --env-file .env morning-agents` |
| Keys already in your shell | `uv run morning-agents` |
| After `uv tool install .`, keys in your shell | `morning-agents` |

`uv tool install .` puts a copy of `morning-agents` on your PATH. Refresh it after pulling changes with `uv tool install . --reinstall`. The keys are covered in [Keys and Secret Managers](secrets.md).

## `morning-agents`

Run the briefing.

```bash
morning-agents [OPTIONS]
```

| Option | Default | Description |
|---|---|---|
| `--agent`, `-a` | `brewmaster`, `devenv`, `pr_queue`, `cross_ref` | Agent to run. Repeat it for more than one. |
| `--parallel / --no-parallel` | `--parallel` | `--no-parallel` runs one agent at a time. |
| `--quiet`, `-q` | off | Titles only, no detail lines. |
| `--json` | off | Print only the JSON. Skip the rendered briefing. |
| `--no-persist` | off | Don't save the run to `runs/`. |

```bash
# two agents only
morning-agents --agent brewmaster --agent devenv

# JSON for scripting
morning-agents --json | jq '.summary'
```

The rendered briefing goes to stderr when the run finishes. The `BriefingOutput` JSON goes to stdout.

Exit code `1` if any agent reported an error, or if `--agent` names an agent that doesn't exist.

## `morning-agents history`

List recent runs, newest first: run ID, number of agents, and findings by severity. Pass a run ID to `show` or `diff`. It holds the run's date and time in UTC.

```bash
morning-agents history [--limit N]
```

| Option | Default | Description |
|---|---|---|
| `--limit` | `10` | Number of runs to show. |

## `morning-agents last`

Render the most recent saved run again. Prints to stderr only.

## `morning-agents show <run-id>`

Render one saved run. Prints to stderr only, and exits `1` if the run doesn't exist.

```bash
morning-agents show brief-2026-03-23-091500
```

## `morning-agents eval`

Run the golden eval suites: Brewmaster, DevEnv and PR Queue on frozen fixtures, graded by the LLM judge, plus Brewmaster on a long package list. Needs `ANTHROPIC_API_KEY`.

```bash
uv run --env-file .env morning-agents eval
```

It always exits `0`. To gate on the result, use `pytest -m golden`. See [Evals](evals.md).

## `morning-agents diff <run-id>`

Compare a baseline run with another run and flag regressions. Exits `1` on a critical flag.

```bash
uv run morning-agents diff brief-2026-03-15-071418
uv run morning-agents diff brief-2026-03-15-071418 --run-b brief-2026-03-16-070201
```

| Option | Default | Description |
|---|---|---|
| `--run-b` | most recent run | The run to compare against the baseline. |

It also exits `1` if a run doesn't exist.

`eval` and `diff` use the `evals` package, which is not part of the global install, so run them with `uv run` from the repo folder.

## Runs directory

Saved runs live in `runs/`, relative to the working directory:

```text
runs/
  brief-2026-03-23-091500.json
  brief-2026-03-22-083012.json
```

Each file is a full `BriefingOutput` JSON object.

## Dashboard

A local web page for browsing saved runs: a run list, one run in detail with its agents and dependency graph, and a diff of two runs.

```bash
cd dashboard
bun install
bun dev
```

Vite runs on Node, and needs 20.19 or later, or 22.12 or later. If `bun dev` fails with `Unexpected token`, your shell has an older Node first: run `nvm use 22`, or the same in your version manager.

Open `http://localhost:5173`. It reads `runs/` through the Vite dev server, so it works under `bun dev` only.
