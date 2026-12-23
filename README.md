# Morning Agents

**Docs: [leeflannery.github.io/morning-agents](https://leeflannery.github.io/morning-agents/)**

A CLI morning briefing for a developer on a Mac, built on Claude and MCP. Run it and three agents work in parallel, each backed by an MCP server, a fourth cross-references what they found, and you get a structured terminal briefing: Homebrew health, dev tool versions and GitHub PRs.

Inspired by Julia Cameron's ["Morning Pages"](https://amzn.to/4d9HFNd) from *The Artist's Way*.

Python is the brains. TypeScript/Bun is the hands. Third-party Go binaries are welcome too. This is a work in progress. More agents are coming. Agents are Python, and the MCP servers they call can be written in any language.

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

At most 4 agents run at once. An agent that fails takes down only the agents that depend on it.

## Agents

| Agent | MCP Server | What it checks | Depth |
|---|---|---|---|
| Brewmaster | `homebrew-mcp` (Bun/TS) | Outdated packages + `brew doctor` warnings | 0 |
| DevEnv | `devenv-mcp` (Bun/TS) | Xcode, VSCode, Node, Python version freshness | 0 |
| PR Queue | `github-mcp-server` (GitHub's Go binary) | PRs awaiting your review + your open PRs | 0 |
| Cross-Reference | none | Correlates findings across depth-0 agents | 1 |

## Dashboard

A local web dashboard lets you browse and compare past briefing runs in your browser.

```bash
cd dashboard
bun install
bun dev
```

Open `http://localhost:5173`. The dashboard reads the `runs/` directory through a Vite dev-server plugin, so it works under `bun dev` only.

It has a run history list, a detail page per run with agent cards and the dependency graph, and a side-by-side diff of any two runs.

---

## Output

The rendered briefing goes to stderr when the run finishes. JSON (`BriefingOutput`) goes to stdout, so it pipes.

```bash
morning-agents | jq '.summary'
morning-agents > briefing.json
```

Every run is saved to `runs/` unless you pass `--no-persist`. A run ID is the file name without `.json`.

```bash
morning-agents history       # list recent runs
morning-agents last          # show the most recent run again
morning-agents show <run-id> # show one run
```

---

## Setup

**Requirements:** macOS, Python 3.13+, uv, Bun, Homebrew, an Anthropic API key and a GitHub token

```bash
git clone https://github.com/LeeFlannery/morning-agents.git
cd morning-agents

uv sync
cd mcp-servers && bun install && cd ..
brew install github-mcp-server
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

Where to get the keys, other secret managers, and what a 401 means: [Keys and Secret Managers](https://leeflannery.github.io/morning-agents/secrets/).

Full setup, including the optional global install, is in the [Quickstart](https://leeflannery.github.io/morning-agents/quickstart/). The examples above that start with a bare `morning-agents` assume that install; without it, type `uv run --env-file .env morning-agents`.

---

## Tests

```bash
uv run pytest -m "not golden and not live"   # free tests, no keys
uv run pytest -m golden -s                   # golden evals, need ANTHROPIC_API_KEY
uv run pytest -m live                        # need a Mac, the MCP servers and all keys
```

**Golden evals** replay frozen tool outputs through each agent and use an LLM judge (Haiku) to grade the findings against written criteria. A suite passes at 80%. You can also run them from the CLI, which prints the judge's reasoning and always exits 0:

```bash
uv run morning-agents eval
```

Both the free tests and the golden evals run on every pull request. Pull requests from forks skip the golden evals, because forks get no secrets. Details: [Evals](https://leeflannery.github.io/morning-agents/evals/).

## Regression detection

Compare two saved runs:

```bash
uv run morning-agents diff <baseline-run-id>
uv run morning-agents diff <baseline-run-id> --run-b <current-run-id>
```

An agent that succeeded before and now fails is a critical flag, and `diff` exits 1. It also warns when the finding count halves, when `action_needed` findings triple, when detail text gets much shorter, and when the DAG stages change.

---

## License

Copyright 2026 Lee Flannery. Morning Agents is licensed under the [Apache License 2.0](LICENSE).
Branding, site content, and related media assets are not included unless explicitly stated.
