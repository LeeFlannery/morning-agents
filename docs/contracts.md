# Contracts

The output of a run is a set of Pydantic models in `morning_agents/contracts/models.py`.

## Enums

### `Severity`

```python
class Severity(str, Enum):
    info = "info"
    warning = "warning"
    action_needed = "action_needed"
```

### `AgentStatus`

```python
class AgentStatus(str, Enum):
    success = "success"
    partial = "partial"
    error = "error"
```

## Core models

### `Finding`

One thing an agent found.

| Field | Type | Description |
|---|---|---|
| `id` | `str` | Unique ID, e.g. `"brew-001"` |
| `source_agent` | `str` | Agent name that produced this |
| `category` | `str` | Free-form category tag |
| `severity` | `Severity` | `info`, `warning` or `action_needed` |
| `title` | `str` | One-line summary |
| `detail` | `str` | Longer description |
| `metadata` | `dict[str, Any]` | Agent-specific data. See [Agents](agents.md) for each agent's keys. |
| `timestamp` | `AwareDatetime` | UTC timestamp |

Put a `tool_id` in `metadata`. Cross-reference rules match on it. The exception is Cross-Reference's own findings, which have none.

### `AgentResult`

Everything one agent returned.

| Field | Type | Description |
|---|---|---|
| `agent_name` | `str` | Agent identifier |
| `agent_display_name` | `str` | Display string with emoji |
| `status` | `AgentStatus` | `success`, `error`, or `partial` when an agent it depends on failed and it ran on the rest |
| `started_at` | `AwareDatetime` | When the agent started |
| `completed_at` | `AwareDatetime` | When it finished |
| `duration_ms` | `int` | Wall time in milliseconds |
| `findings` | `list[Finding]` | All findings |
| `summary` | `Optional[FindingSummary]` | Computed by `compute_summary()` |
| `tool_calls` | `list[ToolCall]` | MCP and Claude calls made |
| `error` | `Optional[str]` | Error message when status is `error`; what was missing when it is `partial` |

The DAG executor calls `compute_summary()` after `agent.run()` returns.

### `CrossReference`

A correlation between findings from different agents.

| Field | Type | Description |
|---|---|---|
| `id` | `str` | Unique ID, e.g. `"xref-node-pr-abc12345"` |
| `severity` | `Severity` | Severity of the correlation |
| `title` | `str` | One-line description |
| `detail` | `str` | Full explanation |
| `source_findings` | `list[str]` | Finding IDs that triggered this |
| `source_agents` | `list[str]` | Agent names involved |
| `timestamp` | `AwareDatetime` | When the cross-reference was generated |

### `BriefingOutput`

The top-level output of a run. Everything else is nested in it.

| Field | Type | Description |
|---|---|---|
| `version` | `str` | `VERSION` from `config.py`, the project version |
| `briefing_id` | `str` | e.g. `"brief-2026-03-23-091500"` |
| `generated_at` | `AwareDatetime` | UTC timestamp |
| `duration_ms` | `int` | Total wall time |
| `agent_results` | `list[AgentResult]` | One per agent |
| `cross_references` | `list[CrossReference]` | Correlated findings |
| `summary` | `BriefingSummary` | Counts and stats |
| `execution` | `Optional[ExecutionMeta]` | DAG stages and dependency graph. Set on every run. |
| `config` | `BriefingConfig` | Runtime config snapshot |

### Supporting models

**`ToolCall`** records a single MCP tool or API call:

```python
class ToolCall(BaseModel):
    tool: str         # tool name
    server: str       # "homebrew-mcp", "anthropic", etc.
    duration_ms: int
    success: bool
```

**`FindingSummary`** stores per-agent finding counts:

```python
class FindingSummary(BaseModel):
    total: int
    by_severity: dict[str, int]
```

**`BriefingSummary`** stores counts for the whole run:

```python
class BriefingSummary(BaseModel):
    agents_run: int
    agents_succeeded: int
    agents_partial: int = 0
    agents_failed: int
    total_findings: int
    by_severity: dict[str, int]
    mcp_servers_used: int
```

**`BriefingConfig`** records what the run was asked to do:

```python
class BriefingConfig(BaseModel):
    agents_enabled: list[str]
    quiet_mode: bool = False
```

**`ExecutionMeta`** records how the run was ordered. `retries` is reserved and always empty today:

```python
class ExecutionMeta(BaseModel):
    stages: list[list[str]]
    dependency_graph: dict[str, list[str]]
    retries: dict[str, int] = {}
```

## JSON Schemas

The output contracts are published as JSON Schema (draft 2020-12), so other tools and coding agents can validate a briefing without reading the Python. The schemas describe the JSON that a run writes, so they mark every field as required, including the ones that have defaults in the models.

| Schema | Describes |
|---|---|
| [`briefing-output.schema.json`](schemas/briefing-output.schema.json) | `BriefingOutput`, with all nested types |
| [`agent-result.schema.json`](schemas/agent-result.schema.json) | `AgentResult` |
| [`finding.schema.json`](schemas/finding.schema.json) | `Finding` |
| [`cross-reference.schema.json`](schemas/cross-reference.schema.json) | `CrossReference` |

The files are generated from the Pydantic models. After changing `models.py`, regenerate them:

```bash
uv run python -m morning_agents.contracts.export_schemas
```

`evals/test_schemas.py` fails if the published files drift from the models.

The docs site also serves an [`llms.txt`](llms.txt) index for coding agents.
