# Morning Agents

One command tells you what needs attention on your Mac before you start work. Three Claude agents check Homebrew, your dev tools and your GitHub pull requests at the same time, each through its own MCP server. A fourth, plain Python, compares their findings. Its one rule so far flags a Node upgrade when you have open PRs about Node. You get a terminal briefing and the same run as typed JSON.

```text
─────────────────── Morning Briefing  2026-03-15 07:14 UTC  ·  4 agents  ·  4.0s ───────────────────

  🍺 Brewmaster
     ACTION  node: 20.11.0 → 22.0.0 (major)
          Major version bump. Review changelog before upgrading.

  🛠️  DevEnv
     ACTION  Node.js: 20.11.0 → 22.0.0 (major)
          Major version behind. Consider upgrading.

  🔀 PR Queue
     ACTION  acme/web#312: Bump node to v22
          PR by sarah, opened 2 days ago. Review requested.
     WARN    acme/api#298: Add Redis caching
          PR by mike, opened 5 days ago. 12 files changed.

  🔗 Cross-Reference
     WARN    Node.js upgrade may affect open PRs
          Node upgrade detected (node: 20.11.0 → 22.0.0 (major), Node.js: 20.11.0 → 22.0.0 (major))
and Node-related PRs are open (acme/web#312: Bump node to v22). Consider coordinating the upgrade
with PR merges.

  5 findings  ·  3 action_needed  ·  2 warning
```

*Example: [eval fixture](evals/golden/cross_ref/upstream_results.json) data with repo names changed, printed by the real renderer.*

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

Python is the brains, TypeScript is the hands. Each agent names its dependencies, and the orchestrator runs whatever is ready at the same time. No agent framework, just `asyncio` and `graphlib`.

## Worth reading the code for

- **Code owns the facts.** Findings use the names and versions the tools reported, and the semver jump sets an upgrade's severity. Claude writes the advice, sets each pull request's priority, and judges a jump only when versions aren't semver. If it skips a package or a pull request, you still get the finding. ([Brewmaster](morning_agents/agents/brewmaster.py))
- **Typed contracts.** Every run is one Pydantic `BriefingOutput`, also published as JSON Schema. A test fails if the two drift apart. ([Contracts](https://leeflannery.github.io/morning-agents/contracts/))
- **Golden evals.** Real agents run on frozen tool output and a Claude judge grades the advice against written criteria. Every check has to pass, and the judge itself is tested on bad advice it must fail. ([Evals](https://leeflannery.github.io/morning-agents/evals/))
- **Regression diff.** `uv run morning-agents diff <run-id>` compares a saved run from `history` with the latest and exits 1 when an agent that succeeded now fails. ([CLI](https://leeflannery.github.io/morning-agents/cli/#morning-agents-diff-run-id))
- **Dashboard.** A local React app to browse saved runs, see their agent graphs and compare two. ([Setup](https://leeflannery.github.io/morning-agents/cli/#dashboard))

To write your own, start with [Adding an Agent](https://leeflannery.github.io/morning-agents/adding-agents/). The tests that need no keys run with `uv run pytest -m "not golden and not live"`. Everything else is in the [docs](https://leeflannery.github.io/morning-agents/). The name nods to Julia Cameron's ["Morning Pages"](https://amzn.to/4d9HFNd) from *The Artist's Way*.

## License

Copyright 2026 Lee Flannery. Morning Agents is licensed under the [Apache License 2.0](LICENSE).
Branding, site content, and related media assets are not included unless explicitly stated.
