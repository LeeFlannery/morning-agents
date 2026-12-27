# Agents

Brewmaster, DevEnv and PR Queue each call MCP tools, hand the results to Claude, and turn the reply into `Finding` objects. Cross-Reference runs after them on their results.

## BrewmasterAgent

- **File:** `morning_agents/agents/brewmaster.py`
- **MCP server:** `homebrew-mcp`, a local TypeScript server on Bun
- **Model:** `claude-haiku-4-5-20251001`
- **Display name:** `🍺 Brewmaster`

Checks Homebrew. Calls two MCP tools at the same time:

- `list_outdated`: outdated packages with installed and latest versions
- `get_doctor_status`: `brew doctor` warnings

The packages go to Claude in batches of 20 for a short assessment of each, so a long list can't overrun the reply limit. Each finding is built from Homebrew's own name and versions, and `semver.classify()` decides the jump. Claude supplies the `detail` text, and the jump only when the versions aren't semver. A package Claude skips is still reported.

If `list_outdated` returns an error, the agent reports an error, not an all-clear. The all-clear also needs `brew doctor` to report a healthy system.

Finding metadata:

| Key | Description |
|---|---|
| `tool_id` | Package name in lowercase, `"brew_doctor"`, or `"homebrew"` on the all-clear finding |
| `package` | Package name |
| `current_version` | Installed version |
| `latest_version` | Latest available |
| `version_jump` | `patch`, `minor`, `major`, `current` or `unknown` |
| `source` | `"homebrew"` or `"brew_doctor"` |

## DevEnvAgent

- **File:** `morning_agents/agents/devenv.py`
- **MCP server:** `devenv-mcp`, a local TypeScript server on Bun
- **Model:** `claude-haiku-4-5-20251001`
- **Display name:** `🛠️  DevEnv`

Checks whether your dev tools are current. Calls four MCP tools at the same time:

- `check_xcode_version`
- `check_vscode_version`
- `check_node_version`
- `check_python_version`

There is always one finding per tool, built from the versions the tool reported, and `semver.classify()` decides the jump. Claude supplies the `detail` text, and the jump only when the versions aren't semver. A tool Claude skips is still reported. When a tool can't report a latest version, the finding says `unknown` and has the category `version_unknown`.

Things to know about the server:

- It looks for tools on a fixed PATH: `/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin`. Node or Python installed through nvm, pyenv, asdf or mise is reported as not installed, or as the system copy. `homebrew-mcp` uses your own PATH first, because `brew doctor` reports on it.
- It looks up latest versions online, from xcodereleases.com, the GitHub API, nodejs.org and endoflife.date, with an 8 second timeout each.
- For Node, "latest" is the latest LTS.

Finding metadata:

| Key | Description |
|---|---|
| `tool_id` | `xcode`, `vscode`, `node` or `python` |
| `tool` | Display name |
| `installed_version` | Installed version |
| `latest_version` | Latest available |
| `version_jump` | `patch`, `minor`, `major`, `current`, `unknown` or `not_installed` |
| `source` | `"devenv"` |

## PRQueueAgent

- **File:** `morning_agents/agents/pr_queue.py`
- **MCP server:** `github-mcp`, which is GitHub's `github-mcp-server` binary
- **Model:** `claude-sonnet-4-6`
- **Display name:** `🔀 PR Queue`

Finds GitHub pull requests that need you. Calls `search_pull_requests` twice at the same time, 20 results each:

- `is:pr is:open review-requested:<user>`: waiting on your review
- `is:pr is:open author:<user>`: your own open pull requests

`<user>` is `GITHUB_USERNAME`.

If a search fails, for example because GitHub rejects the token, the agent reports an error with GitHub's message. Only a search that succeeds with no results is an all-clear, and then Claude is not called.

Timestamps get a relative form such as `"3 days ago"` from `time_context.relative_time()` before the pull requests go to Claude, which sets the priority of each and writes the `detail`. Every pull request GitHub returned gets a finding, even one Claude skips, and its repo, number, title and link come from GitHub. Claude is told it has no CI results, review comments or diffs, because the agent does not fetch them.

Finding metadata:

| Key | Description |
|---|---|
| `tool_id` | `"github_pr"` |
| `pr_id` | Pull request number |
| `pr_title` | Pull request title, without the repo |
| `repo` | `owner/repo` |
| `url` | GitHub URL |
| `source` | `"github"` |

## CrossRefAgent

- **File:** `morning_agents/agents/cross_ref.py`
- **MCP server:** none
- **Model:** none
- **Display name:** `🔗 Cross-Reference`
- **Depends on:** `brewmaster`, `devenv`, `pr_queue`

Runs after the other three and receives their results as `upstream`. It applies the rules in `skills/cross_reference.py`. The one rule today links a Node upgrade finding to open pull requests that name Node, npm or nvm in the title.

If some of the three failed, it runs on the rest and its status is `partial`. If all of them failed, it is skipped and its status is `error`.

It is plain Python: no Claude call and no MCP tools. Its findings have `category = "cross_reference"` and carry no `tool_id`.

Finding metadata:

| Key | Description |
|---|---|
| `source_findings` | IDs of the findings that triggered this one |
| `source_agents` | Names of the agents involved |
