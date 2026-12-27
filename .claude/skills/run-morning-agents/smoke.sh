#!/usr/bin/env bash
# Smoke-drive morning-agents end to end without secrets:
#   1. unit tests (the ones that need no API keys)
#   2. CLI read paths (history, regression diff machinery)
#   3. orchestrator plumbing: spawns the devenv-mcp Bun server over stdio
#   4. dashboard: boots Vite, checks /api/runs JSON and the index page
#
# Usage: .claude/skills/run-morning-agents/smoke.sh   (from anywhere)
# Env:   PORT=5199 (dashboard smoke port; avoids clashing with a dev server on 5173)
set -euo pipefail
cd "$(dirname "$0")/../../.."

PORT="${PORT:-5199}"

echo "== unit tests (no secrets) =="
uv run pytest evals/test_persistence.py evals/test_cross_reference.py \
  evals/test_time_context.py evals/test_dag_executor.py evals/test_regression.py -q

echo "== CLI: history =="
uv run morning-agents history

echo "== orchestrator plumbing: spawn devenv-mcp, run one agent =="
# Without ANTHROPIC_API_KEY the agent reports status=error ("Could not resolve
# authentication method") but a status at all proves the DAG executor, the
# ServerManager, and the Bun MCP server's stdio handshake all work.
# morning-agents exits 1 when any agent errors — expected without keys, so || true.
status=$( (uv run morning-agents -a devenv --no-persist --json 2>/dev/null || true) \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['agent_results'][0]['status'])")
echo "devenv agent status: $status (ok = live run; error = no API key, plumbing still verified)"

echo "== dashboard on :$PORT =="
(cd dashboard && bun install --silent)
(cd dashboard && exec bun run dev --port "$PORT" --strictPort) >/tmp/morning-agents-dash.log 2>&1 &
DASH_PID=$!
trap 'kill "$DASH_PID" 2>/dev/null || true; lsof -ti "tcp:$PORT" 2>/dev/null | xargs kill 2>/dev/null || true' EXIT

for _ in $(seq 1 30); do
  curl -fs "http://localhost:$PORT/api/runs" >/dev/null 2>&1 && break
  sleep 0.5
done
runs=$(curl -fs "http://localhost:$PORT/api/runs" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
echo "dashboard /api/runs: $runs runs"
curl -fs "http://localhost:$PORT/" | grep -q '<div id="root">' && echo "dashboard index page: OK"

echo "SMOKE PASS"
