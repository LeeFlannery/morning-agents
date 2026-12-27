---
name: docsmaster
description: Audit and update all morning-agents documentation. Reads the full codebase and syncs README.md and mkdocs docs to match the current source. Use when documentation may be stale after a session of changes.
disable-model-invocation: true
allowed-tools: Read, Glob, Grep, Edit, Write
---

# Docsmaster

You are auditing and updating the morning-agents documentation. Do a thorough read of the project source, then sync every doc to match reality. No guessing — read the actual code.

## Step 1: Read the source

Read these files completely:

**Agents:**
- `morning_agents/agents/base.py`
- `morning_agents/agents/brewmaster.py`
- `morning_agents/agents/devenv.py`
- `morning_agents/agents/pr_queue.py`
- `morning_agents/agents/cross_ref.py`
- Any other files in `morning_agents/agents/`

**Orchestrator:**
- `morning_agents/orchestrator/orchestrator.py`
- `morning_agents/orchestrator/dag_executor.py`
- `morning_agents/orchestrator/resources.py`
- `morning_agents/orchestrator/server_manager.py`

**Contracts and config:**
- `morning_agents/contracts/models.py`
- `morning_agents/config.py`
- `morning_agents/cli.py`
- `morning_agents/persistence.py`

**MCP servers (skim for tool names):**
- `mcp-servers/homebrew-mcp/index.ts`
- `mcp-servers/devenv-mcp/index.ts`

## Step 2: Read the current docs

Read every doc file:
- `README.md`
- `docs/index.md`
- `docs/quickstart.md`
- `docs/architecture.md`
- `docs/agents.md`
- `docs/contracts.md`
- `docs/skills.md`
- `docs/cli.md`
- `docs/adding-agents.md`
- `mkdocs.yml`

## Step 3: Audit for staleness

For each doc, check:
- Does the architecture description match the actual orchestrator code?
- Are all agents listed with correct names, display names, MCP servers, and `depends_on`?
- Does the `BaseAgent` contract in the guide match `base.py`?
- Are the `run()` signatures accurate (including `upstream` param)?
- Is `ExecutionMeta` / `BriefingOutput` structure documented correctly?
- Does the adding-agents guide reflect the current pattern (including `depends_on`, `workspace_type`, `ResourceContext`)?
- Are the MCP tool names in `agents.md` accurate vs the actual MCP server source?
- Is `mkdocs.yml` nav correct (no missing or extra pages)?
- Is the README architecture diagram accurate?

## Step 4: Update stale docs

Edit only what is wrong or missing. Do not rewrite docs that are already accurate. Preserve existing voice, tone, and formatting. Use targeted edits — do not rewrite entire files unless they are fundamentally broken.

## Step 5: Report

When done, summarize:
- Which files you changed and what specifically was wrong
- Which files you checked and found accurate
- Anything in the source that probably SHOULD be documented but isn't yet
