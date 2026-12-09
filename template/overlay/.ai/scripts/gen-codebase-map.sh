#!/usr/bin/env bash
# Regenerates the "Directory tree" block in knowledge/{{CODE_REPO}}/codebase-map.md
# Usage (from the code repo root): .ai/scripts/gen-codebase-map.sh [code-dir] [depth]
# Example: .ai/scripts/gen-codebase-map.sh src 3
# Run it monthly (or in CI) to keep the map current.
set -euo pipefail

ROOT="${1:-.}"
DEPTH="${2:-3}"
MAP="$(dirname "$0")/../knowledge/{{CODE_REPO}}/codebase-map.md"
EXCLUDE='node_modules|.git|dist|build|coverage|vendor|__pycache__|.next|target'

if command -v tree >/dev/null 2>&1; then
  TREE="$(tree -d -L "$DEPTH" -I "$EXCLUDE" --noreport "$ROOT")"
else
  TREE="$(cd "$ROOT" && find . -type d -maxdepth "$DEPTH" | grep -Ev "/($EXCLUDE)(/|$)" | sort | sed 's|^\./||')"
fi

python3 - "$MAP" "$TREE" <<'PY'
import sys, re, datetime
path, tree = sys.argv[1], sys.argv[2]
s = open(path, encoding="utf-8").read()
block = "<!-- AUTO-GENERATED:START -->\n```\n" + tree + "\n```\n<!-- AUTO-GENERATED:END -->"
s = re.sub(r"<!-- AUTO-GENERATED:START -->.*?<!-- AUTO-GENERATED:END -->", lambda m: block, s, flags=re.S)
s = re.sub(r"^updated: .*$", "updated: " + datetime.date.today().isoformat(), s, count=1, flags=re.M)
open(path, "w", encoding="utf-8").write(s)
print("Updated", path)
PY
