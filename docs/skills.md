# Skills

Shared helpers in `morning_agents/skills/`.

## `mcp_utils.py`

Helpers for MCP tool results and model replies.

### `call_tool(session, tool_name, arguments, timeout=30.0)`

Calls an MCP tool and returns the raw `CallToolResult`. It waits up to `timeout` seconds and retries once.

```python
result = await call_tool(session, "list_outdated", {})
```

### `parse_tool_result(result) → dict`

Parses the first text block of a tool result as JSON, after stripping code fences. Raises `ToolError` with the tool's message if the tool reported an error, and `json.JSONDecodeError` if the text is not JSON.

### `extract_json(text) → dict | list`

Parses the JSON value in a model reply. It ignores code fences and any text before or after the JSON, and raises `json.JSONDecodeError` if the JSON is missing or cut off. Use it on Claude responses.

```python
parsed = extract_json(response.content[0].text)
```

### `parse_failure_message(response) → str`

Builds the error text for a reply that `extract_json` could not parse. If the reply stopped at the `max_tokens` limit, it says so.

### `strip_fences(text) → str`

Strips Markdown code fences from a string. `parse_tool_result` uses it.

## `semver.py`

### `classify(current, latest) → str`

Compares two version strings and returns `"patch"`, `"minor"`, `"major"`, `"current"` or `"unknown"`.

```python
classify("20.0.0", "22.0.0")    # "major"
classify("1.2.3", "1.2.4")      # "patch"
classify("1.2.3", "1.2.3")      # "current"
classify("22.1.0", "20.9.0")    # "current": installed is ahead of latest
classify("4.1.1_1", "4.1.1_2")  # "patch": newer Homebrew revision
classify("16.2", "16.3")        # "minor": short versions are padded
classify("abc", "1.0.0")        # "unknown"
```

## `severity.py`

### `from_version_jump(jump) → Severity`

Maps a version jump to a `Severity`.

| Jump | Severity |
|---|---|
| `"major"` | `action_needed` |
| `"minor"` | `warning` |
| `"patch"` | `info` |
| `"current"` | `info` |
| `"unknown"` | `warning` |
| `"not_installed"` | `warning` |

Anything else maps to `warning`.

## `time_context.py`

### `relative_time(dt) → str`

Turns a datetime into a relative phrase.

```python
relative_time(two_hours_ago)    # "2 hours ago"
relative_time(a_day_ago)        # "yesterday"
relative_time(three_days_ago)   # "3 days ago"
relative_time(just_now)         # "just now"
```

## `timing.py`

### `elapsed_ms(start, end) → int`

Milliseconds between two `datetime` objects.

### `ms_timer()`

A context manager that records elapsed milliseconds into a one-element list, so the value can be read after the block.

```python
with ms_timer() as elapsed:
    result = await some_async_call()
duration = elapsed[0]  # ms
```

## `cross_reference.py`

The correlation rules. [Architecture](architecture.md#cross-reference-rules) shows where they run.

### `CorrelationRule`

The abstract base class. Implement `apply(results: list[AgentResult]) -> list[CrossReference]` to write a rule.

### `NodeUpgradeVsPRRule`

Fires when any agent reports a Node upgrade and PR Queue has a Node-related pull request open. It emits one `warning` cross-reference. It needs both of these:

- A finding with `tool_id == "node"` and severity `warning` or `action_needed`. That can be DevEnv's Node check or Brewmaster's `node` formula.
- A finding with `tool_id == "github_pr"` whose `pr_title` has `node`, `nodejs`, `node.js`, `npm` or `nvm` as a word, with or without a version (`node20`).

### `CORRELATION_RULES`

The list of active rules. Add a `CorrelationRule` instance here to turn it on.

### `find_cross_references(results) → list[CrossReference]`

Runs every rule in `CORRELATION_RULES` and returns the combined list.
