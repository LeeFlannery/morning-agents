# morning-agents

A Python CLI that runs a morning briefing for a developer on a Mac. Four agents check Homebrew, your dev tools and your GitHub pull requests, and each run produces one JSON document with every finding in it.

Inspired by Julia Cameron's ["Morning Pages"](https://amzn.to/4d9HFNd) from *The Artist's Way*. Python is the brains. TypeScript/Bun is the hands.

[Quickstart](quickstart.md){ .md-button .md-button--primary }
[Keys and Secret Managers](secrets.md){ .md-button }
[Source on GitHub](https://github.com/LeeFlannery/morning-agents){ .md-button }

You need macOS, Python 3.13+, uv, Bun, Homebrew, an Anthropic API key and a GitHub token.

## What a run does

1. Starts the MCP servers the agents need.
2. Runs the agents as a dependency graph, in parallel where it can.
3. Correlates findings across agents.
4. Saves the full result to `runs/`.
5. Prints the briefing to your terminal and the JSON to stdout.

## Agents

| Agent | MCP server | Checks |
|---|---|---|
| Brewmaster | `homebrew-mcp` (TypeScript on Bun) | Outdated Homebrew packages and `brew doctor` warnings |
| DevEnv | `devenv-mcp` (TypeScript on Bun) | Xcode, VS Code, Node and Python versions |
| PR Queue | `github-mcp-server` (GitHub's Go binary) | Pull requests waiting on your review, and your own open ones |
| Cross-Reference | none | Links between the findings of the other three |

Details for each are on the [Agents](agents.md) page.

## How it is built

```text
morning-agents (Python CLI)
  └─ Orchestrator
       ├─ ServerManager  ←→ stdio ←→ homebrew-mcp       (Bun/TS)
       │                 ←→ stdio ←→ devenv-mcp         (Bun/TS)
       │                 ←→ stdio ←→ github-mcp-server  (Go)
       │
       │  depth 0, run together
       ├─ Brewmaster       → findings
       ├─ DevEnv           → findings
       ├─ PR Queue         → findings
       │
       │  depth 1, gets the results above
       └─ Cross-Reference  → findings
```

- [Architecture](architecture.md): the orchestrator, the dependency graph and the MCP server processes.
- [Contracts](contracts.md): the Pydantic models behind the output, published as [JSON Schemas](contracts.md#json-schemas).
- [Evals](evals.md): golden evals graded by an LLM judge, run on every pull request.
- [Adding an Agent](adding-agents.md): write one, register it, give it an eval.

## Output

| Stream | What goes there |
|---|---|
| stderr | The briefing, rendered with [Rich](https://github.com/Textualize/rich) when the run finishes |
| stdout | The same run as JSON (`BriefingOutput`) |

So stdout pipes cleanly:

```bash
uv run --env-file .env morning-agents | jq '.summary'
uv run --env-file .env morning-agents > briefing.json
```

`--json` skips the rendered briefing and prints only the JSON.

## For coding agents

The site serves an [`llms.txt`](llms.txt) index, and the output contracts as JSON Schema: [`BriefingOutput`](schemas/briefing-output.schema.json), [`AgentResult`](schemas/agent-result.schema.json), [`Finding`](schemas/finding.schema.json) and [`CrossReference`](schemas/cross-reference.schema.json).
