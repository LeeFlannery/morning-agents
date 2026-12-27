#!/usr/bin/env bash
# Stop hook: if source changed this session but docs/ did not, show a
# non-blocking nudge to run the docsmaster skill. Always exits 0 so it can
# never block stopping.
set -uo pipefail

cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0

# porcelain catches modified, staged, and untracked files alike
changed=$(git status --porcelain 2>/dev/null | cut -c4-) || exit 0

if printf '%s\n' "$changed" | grep -qE '^(morning_agents|mcp-servers)/' \
   && ! printf '%s\n' "$changed" | grep -q '^docs/'; then
  printf '{"systemMessage": "Source changed without docs updates - consider running the docsmaster skill."}\n'
fi

exit 0
