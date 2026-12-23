#!/bin/sh
# Rebuild the generated KB index in the background: ~2s, must never make a git command feel slow
# or fail. Errors are left for the MCP server (which rebuilds on startup) and kb_refresh.py to report.
root="$(git rev-parse --show-toplevel)" || exit 0
[ -f "$root/knowledge-base/scripts/build_index.py" ] || exit 0
( "${KB_PYTHON:-python3}" "$root/knowledge-base/scripts/build_index.py" >/dev/null 2>&1 ) &
exit 0
