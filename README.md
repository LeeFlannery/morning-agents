# Morning Agents

One command tells you what needs attention on your Mac before you start work. Three Claude agents check Homebrew, your dev tools and your GitHub pull requests at the same time, each through its own MCP server. A fourth agent, plain Python, links related findings, such as a Node upgrade and the PR that bumps Node. You get a briefing in the terminal and the same run as typed JSON.

```text
$ morning-agents --quiet

─────── Morning Briefing  2026-03-15 07:14 UTC  ·  4 agents  ·  4.0s ───────

  🍺 Brewmaster
     ACTION  node: 20.11.0 → 22.0.0 (major)

  🛠️  DevEnv
     ACTION  Node.js: 20.11.0 → 22.0.0 (major)

  🔀 PR Queue
     ACTION  acme/web#312: Bump node to v22
     WARN    acme/api#298: Add Redis caching

  🔗 Cross-Reference
     WARN    Node.js upgrade may affect open PRs

  🔗 Cross-References
   ⚠️  Node.js upgrade may affect open PRs

  5 findings  ·  3 action_needed  ·  2 warning
```

*Example only: sample data from the repo's [eval fixtures](evals/golden/cross_ref/upstream_results.json), with repo names changed, printed by the real renderer. Without `--quiet`, each finding also gets a line or two of detail.*

The name nods to Julia Cameron's ["Morning Pages"](https://amzn.to/4d9HFNd) from *The Artist's Way*.

## Run it

You need macOS, Python 3.13+, [uv](https://docs.astral.sh/uv/), [Bun](https://bun.sh/), [Homebrew](https://brew.sh/), an Anthropic API key and a GitHub token.

```bash
git clone https://github.com/LeeFlannery/morning-agents.git
cd morning-agents
uv sync
(cd mcp-servers && bun install)
brew install github-mcp-server

cp .env.example .env   # fill in the three values
uv run --env-file .env morning-agents
```

No GitHub token handy? Add `--agent brewmaster --agent devenv` and the Anthropic key is enough.

The briefing goes to stderr and the JSON to stdout, so `| jq '.summary'` works. The [Quickstart](https://leeflannery.github.io/morning-agents/quickstart/) covers a global install and troubleshooting. [Keys and Secret Managers](https://leeflannery.github.io/morning-agents/secrets/) covers 1Password, Keychain and others.

## How it works

```mermaid
flowchart LR
    brew["homebrew-mcp<br/>TypeScript on Bun"] <-->|stdio| B[Brewmaster]
    dev["devenv-mcp<br/>TypeScript on Bun"] <-->|stdio| D[DevEnv]
    gh["github-mcp-server<br/>GitHub's Go binary"] <-->|stdio| P[PR Queue]
    B --> X[Cross-Reference]
    D --> X
    P --> X
```

Python is the brains, TypeScript is the hands. Each agent names the agents it depends on, and the orchestrator sorts that graph and runs everything that is ready at once. There is no agent framework: the orchestrator is plain `asyncio` and `graphlib`.

## Worth reading the code for

- **Code owns the facts.** Homebrew findings are built from the names and versions Homebrew reported, and semver sets the severity. Claude writes the assessment. If it skips a package, you still get the finding. ([Brewmaster](morning_agents/agents/brewmaster.py))
- **Typed contracts.** Every run is one Pydantic `BriefingOutput`, also published as JSON Schema. A test fails if the two drift apart. ([Contracts](https://leeflannery.github.io/morning-agents/contracts/))
- **Golden evals.** Real agents run on frozen tool output and a second Claude model grades the findings against written criteria. A suite needs 80% to pass, and they run on pull requests. ([Evals](https://leeflannery.github.io/morning-agents/evals/))
- **Regression diff.** `uv run morning-agents diff <run-id>` compares a saved run with the latest one and exits 1 when an agent that used to succeed now fails. ([CLI](https://leeflannery.github.io/morning-agents/cli/#morning-agents-diff-run-id))
- **Dashboard.** A local React app to browse saved runs, see each run's agent graph and compare two side by side. ([Setup](https://leeflannery.github.io/morning-agents/cli/#dashboard))

To write your own, start with [Adding an Agent](https://leeflannery.github.io/morning-agents/adding-agents/). The tests that need no keys run with `uv run pytest -m "not golden and not live"`. Everything else is in the [docs](https://leeflannery.github.io/morning-agents/).

## License

Copyright 2026 Lee Flannery. Morning Agents is licensed under the [Apache License 2.0](LICENSE).
Branding, site content, and related media assets are not included unless explicitly stated.
