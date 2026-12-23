# Morning Agents

**[MKDocs Complete documentation here!](https://leeflannery.github.io/morning-agents/)**

A CLI morning briefing tool powered by Claude and MCP. Every morning, a set of agents runs in parallel, each backed by an MCP server, and drops a structured terminal briefing: Homebrew health, dev tool versions, GitHub PRs, and anything else you wire up.

Inspired by Julia Cameron's ["Morning Pages"](https://amzn.to/4d9HFNd) from *The Artist's Way*.

Python is the brains. TypeScript/Bun is the hands. Third-party Go binaries are welcome too. This is a work in progress. More agents are coming, and because the agent layer is built on MCP, you can add your own in any language.

---

## Architecture

A Python orchestrator spawns MCP servers as child processes over stdio. Agents declare dependencies on each other via `depends_on`. The orchestrator resolves the graph with `graphlib.TopologicalSorter` and runs each depth tier concurrently.

```
morning-agents (Python CLI)
    └── Orchestrator
            ├── ServerManager  ←→  stdio  ←→  homebrew-mcp (Bun/TS)
            │                  ←→  stdio  ←→  devenv-mcp (Bun/TS)
            │                  ←→  stdio  ←→  github-mcp-server (Go binary)
            │
            │  depth 0 (no deps, run concurrently)
            ├── BrewmasterAgent  → Finding[]
            ├── DevEnvAgent      → Finding[]
            ├── PRQueueAgent     → Finding[]
            │
            │  depth 1 (waits for depth 0, receives upstream results)
            └── CrossRefAgent    → Finding[]
```

MCP servers can be written in any language. Agents declare `depends_on = [...]` to receive upstream results. The `ResourceContext` provides each agent with a semaphore, isolated workspace, and server access.

## Agents

| Agent | MCP Server | What it checks | Depth |
|---|---|---|---|
| Brewmaster | `homebrew-mcp` (Bun/TS) | Outdated packages + `brew doctor` warnings | 0 |
| DevEnv | `devenv-mcp` (Bun/TS) | Xcode, VSCode, Node, Python version freshness | 0 |
| PR Queue | `github-mcp-server` (Go) | PRs awaiting your review + your open PRs | 0 |
| Cross-Reference | none | Correlates findings across depth-0 agents | 1 |

## Dashboard

A local web dashboard lets you browse and compare past briefing runs in your browser.

```bash
cd dashboard
bun install
bun dev
```

Open `http://localhost:5173`. The dashboard reads from the `runs/` directory via a Vite dev-server plugin -- no separate backend needed.

Features: run history list, per-run detail with agent cards and DAG visualization, and side-by-side diff between any two runs.

---

## Output

Rich rendering goes to stderr. JSON (`BriefingOutput`) goes to stdout, pipeable and scriptable.

```bash
morning-agents | jq '.summary'
morning-agents > briefing.json
```

Every run is persisted to `runs/` and viewable with the built-in subcommands:

```bash
morning-agents history       # list recent runs
morning-agents last          # replay most recent run
morning-agents show <run-id> # show a specific run
uv run morning-agents eval          # golden evals against frozen fixtures
uv run morning-agents diff <run-id> # regression report vs. most recent run
```

---

## Setup

**Requirements:** Python 3.13+, uv, Bun, Homebrew

```bash
git clone https://github.com/LeeFlannery/morning-agents.git
cd morning-agents

uv sync
cd mcp-servers && bun install && cd ..
brew install github-mcp-server

uv tool install .
```

**Secrets:** morning-agents needs `ANTHROPIC_API_KEY`, `GITHUB_TOKEN` and `GITHUB_USERNAME` in its environment. It does not read `.env` by itself.

```bash
cp .env.example .env
# fill in the three values, then run from the repo folder:
uv run --env-file .env morning-agents
```

Or keep them in 1Password, with an `op.env` file of `op://vault/item/field` references that you write yourself:

```bash
op run --env-file=op.env -- uv run morning-agents
```

Where to get the keys, other secret managers, and what a 401 means: [Keys and Secrets](https://leeflannery.github.io/morning-agents/secrets/).

Full setup in the [Quickstart](https://leeflannery.github.io/morning-agents/quickstart/).

---

## Tests

```bash
uv run pytest -m "not golden and not live"   # free tests, no keys
uv run pytest -m golden -s                   # golden evals, need ANTHROPIC_API_KEY
uv run pytest -m live                        # need a Mac, the MCP servers and all keys
```

**Golden evals** replay frozen tool outputs through each agent and use an LLM judge (Haiku) to grade the findings against written criteria. An agent passes at 80%. You can also run them from the CLI:

```bash
uv run morning-agents eval
```

Both the free tests and the golden evals run on every pull request. Details: [Evals](https://leeflannery.github.io/morning-agents/evals/).

## Regression Detection

Compare two saved runs to detect output degradation:

```bash
uv run morning-agents diff <baseline-run-id>
uv run morning-agents diff <baseline-run-id> --run-b <current-run-id>
```

Flags agent failures, finding count drops, detail quality drops, and DAG stage changes. Exits non-zero if any critical regression is found.

---

## License

Copyright 2026 Lee Flannery. Morning Agents is licensed under the [Apache License 2.0](LICENSE).
Branding, site content, and related media assets are not included unless explicitly stated.
