#!/usr/bin/env bash
# PostToolUse hook: reminds Claude when a source-of-truth file with a known
# mirror is edited. Exit 2 feeds stderr back to Claude as feedback; it does
# not undo or block anything (the tool has already run).
set -uo pipefail

file_path=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null) || exit 0

case "$file_path" in
  */morning_agents/contracts/*)
    echo "Pydantic contracts changed: the Zod mirror in dashboard/src/schemas.ts must stay in sync. Update it now, or confirm the schema shape did not change." >&2
    exit 2
    ;;
  */morning_agents/config.py)
    echo "config.py changed: if VERSION was bumped, update the badge in dashboard/src/components/Shell.tsx to match." >&2
    exit 2
    ;;
esac

exit 0
