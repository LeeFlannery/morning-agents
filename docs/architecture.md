# Architecture

```text
CLI (cli.py)
  └─ Orchestrator (orchestrator/)
       ├─ ServerManager       starts MCP servers, holds their sessions
       ├─ ResourceContext     semaphore, workspace root, briefing ID
       ├─ execute_dag()       runs agents in dependency order
       │    ├─ depth 0: Brewmaster, DevEnv, PR Queue   (together)
       │    └─ depth 1: Cross-Reference                (gets depth-0 results)
       ├─ persist_briefing()  writes runs/brief-YYYY-MM-DD-HHMMSS.json
       └─ BriefingOutput      the final contract, JSON to stdout
```

## Components

### CLI

`morning_agents/cli.py`

A Typer app. It parses options, picks the agent classes, runs the orchestrator and renders the result. `history`, `last` and `show` read saved runs through the persistence layer. `eval` and `diff` call into `evals/`.

### Orchestrator

`morning_agents/orchestrator/`

| Module | Does |
|---|---|
| `orchestrator.py` | One briefing from start to finish: setup, DAG execution, result assembly, save |
| `dag_executor.py` | `execute_dag()`: topological sort, concurrency, failure isolation |
| `server_manager.py` | Starts and stops MCP server processes, holds each `ClientSession` |
| `resources.py` | `ResourceContext`, passed to every agent |

How `execute_dag()` runs the agents:

1. It builds the dependency graph from each agent's `depends_on`.
2. A dependency that isn't in the run is ignored, so `--agent cross_ref --agent devenv` still works.
3. `graphlib.TopologicalSorter.get_ready()` yields the agents whose dependencies are done, and that group runs together under `asyncio.gather`.
4. An agent fails by raising, timing out or returning `error`. An agent that depends on it runs on the dependencies that worked, and its result is marked `partial`. If all of its dependencies failed, it is skipped and marked `error`. The others still run.
5. A shared `asyncio.Semaphore` allows at most 4 agents in `run()` at once (`MAX_CONCURRENT_API_CALLS`). `--no-parallel` makes it 1. Calls inside one agent, such as Brewmaster's batches, are not limited by it.

### ResourceContext

`morning_agents/orchestrator/resources.py`

A frozen dataclass given to every agent when it is constructed:

- `semaphore`: the gate from step 5
- `workspace_root`: base path for agent workspaces (`runs/`)
- `briefing_id`: the current run ID
- `server_manager`: the running `ServerManager`

An agent with `workspace_type` set to `"scratch"` or `"persistent"` gets a `runs/<briefing_id>/<agent_name>/` directory from `self.workspace`. The two values behave the same today, and none of the four shipped agents uses a workspace.

### BaseAgent

`morning_agents/agents/base.py`

The abstract base class. A subclass defines three class attributes and two methods:

```python
class MyAgent(BaseAgent):
    name = "my_agent"                  # unique key, used in depends_on
    display_name = "My Agent"          # shown in terminal output
    mcp_servers = ["some-mcp"]         # servers this agent needs

    # Optional:
    depends_on = ["other_agent"]       # upstream agents (default: [])
    workspace_type = "scratch"         # "none" (default) | "scratch" | "persistent"
    model = HAIKU                      # default: MODEL from config.py

    def get_system_prompt(self) -> str: ...

    async def run(
        self,
        sessions: dict[str, ClientSession],
        upstream: dict[str, AgentResult] | None = None,
    ) -> AgentResult: ...
```

`upstream` is `None` for agents with no dependencies, and `{agent_name: AgentResult}` for agents that declared `depends_on`.

### ServerManager

`morning_agents/orchestrator/server_manager.py`

Starts MCP servers as child processes over stdio and shuts them down after the run. If several agents need the same server, it starts once and they share the session. Server definitions are in `SERVER_REGISTRY` in `config.py`.

### Persistence

`morning_agents/persistence.py`

Saves and loads runs as JSON files in `runs/`, named `brief-YYYY-MM-DD-HHMMSS.json`.

### Cross-reference rules

`morning_agents/skills/cross_reference.py`

Each `CorrelationRule` receives every `AgentResult` and returns `CrossReference` objects. Active rules are listed in `CORRELATION_RULES`. `CrossRefAgent` runs them as a DAG node with `depends_on = ["brewmaster", "devenv", "pr_queue"]`. The one rule that ships is described under [Skills](skills.md#cross_referencepy).

## Data flow

For an agent that calls Claude:

```text
MCP tool call → raw result
  → parse_tool_result() → dict
  → Claude (messages.create) → text
  → extract_json() → dict
  → Finding objects
  → AgentResult
```

PR Queue parses GitHub's search reply with its own `parse_search_result()`. Cross-Reference calls neither MCP nor Claude.

Then, for the run:

```text
all AgentResults
  → CrossRefAgent correlates findings (depth 1)
  → BriefingOutput (agent_results, cross_references, execution)
  → persist_briefing() → runs/brief-*.json
  → stderr (rendered briefing) and stdout (JSON)
```

## ExecutionMeta

Every `BriefingOutput` has an `execution` field that records how the run was ordered:

```json
{
  "execution": {
    "stages": [["brewmaster", "devenv", "pr_queue"], ["cross_ref"]],
    "dependency_graph": {
      "brewmaster": [],
      "devenv": [],
      "pr_queue": [],
      "cross_ref": ["brewmaster", "devenv", "pr_queue"]
    },
    "retries": {}
  }
}
```

`retries` is reserved. It is always empty today.

## Stdout and stderr

| Stream | Content | Why |
|---|---|---|
| stderr | The rendered briefing, printed once when the run finishes | For reading; stays out of pipes |
| stdout | `BriefingOutput` JSON | For piping and scripts |
