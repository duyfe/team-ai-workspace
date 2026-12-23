#!/usr/bin/env bash
# Share workspace changes with the team: commit .ai/ changes (task logs, progress, notes,
# run reports) → pull --rebase → push → re-sync agents/skills.
# Run by hand (start / end of day) or automatically from the code repo's pre-push hook.
# Usage: scripts/share.sh [repo] [--quiet]
set -uo pipefail

QUIET=0; ARGS=()
for a in "$@"; do [[ "$a" == --quiet ]] && QUIET=1 || ARGS+=("$a"); done
say() { (( QUIET )) || echo "$*"; }

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SHARE_BRANCH="{{WS_BRANCH}}"
# Resolve the repo to an absolute path before cd'ing into the workspace ("." means the caller's dir)
REPO="$(cd "${ARGS[0]:-$WS/../{{CODE_REPO}}}" 2>/dev/null && pwd)" || REPO=""
cd "$WS"

# Never inherit a caller's repo-local git vars (GIT_DIR, ...): they would point every git
# command below at the code repo instead of the workspace.
unset $(git rev-parse --local-env-vars 2>/dev/null)
# Mark our own push so the code repo's pre-push hook does not start share.sh again.
export AI_WS_SHARING=1

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { say "share: workspace is not a git repo — changes stay on this machine"; exit 0; }
# Safety net: only touch the workspace's own repository.
if [[ "$(git rev-parse --show-toplevel 2>/dev/null)" != "$(pwd -P)" ]]; then
  echo "share: git does not point at the workspace ($WS) — stopping, nothing committed/pushed" >&2
  exit 1
fi

# Shared data lives on one branch. On another branch (someone editing the workspace itself) an
# auto-commit would mix status notes into that branch and the pull/push would target it.
branch="$(git branch --show-current 2>/dev/null)"
if [[ "$branch" != "$SHARE_BRANCH" ]]; then
  echo "share: workspace is on branch '${branch:-detached}', not $SHARE_BRANCH — skipped. Commit / merge that branch, then 'git switch $SHARE_BRANCH' to share." >&2
  exit 0
fi

# Row-level merge for progress.md / plan.md (.gitattributes merge=table-rows), so two people
# editing adjacent task rows do not conflict. Registered here because git config is per clone;
# without python3 git keeps its normal text merge.
# Python 3.8+: python3 on macOS / Linux, python on Windows (skips the Store alias stub)
PY=""; for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then PY="$c"; break; fi
done
if [[ -n "$PY" ]]; then
  drv="$PY scripts/merge-table-rows.py %O %A %B %L"
  [[ "$(git config --get merge.table-rows.driver)" == "$drv" ]] || {
    git config merge.table-rows.name "row-level merge for markdown tables (ai-workspace)"
    git config merge.table-rows.driver "$drv"
  }
fi

who="$(git config user.name || whoami)"
# Only shared data is committed automatically; agents/skills/scripts changes go through review
git add -A overlay/.ai
if ! git diff --cached --quiet; then
  n="$(git diff --cached --name-only | wc -l | tr -d ' ')"
  git commit -q -m "status: $who $(date '+%Y-%m-%d %H:%M') ($n files)" && say "share: committed $n file(s)"
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  say "share: no remote — committed locally, not shared yet"
  exit 0
fi

if ! git pull -q --rebase --autostash; then
  git rebase --abort >/dev/null 2>&1 || true
  echo "share: CONFLICT (or network error) while pulling the workspace — open $WS, run 'git pull --rebase' and resolve (usually progress.md). The code push is not affected." >&2
  exit 1
fi

git push -q 2>/dev/null && say "share: workspace pushed" || { echo "share: push failed (network / permissions?)" >&2; exit 1; }

# Teammates' knowledge changes → rebuild this machine's index (best effort: errors never fail the share)
if [[ -n "$PY" && -f overlay/.ai/scripts/know.py && -f overlay/.ai/knowledge/_meta.yaml ]]; then
  "$PY" overlay/.ai/scripts/know.py index --quiet >/dev/null 2>&1 && say "share: knowledge index rebuilt" \
    || say "share: knowledge has errors, index not rebuilt — python3 overlay/.ai/scripts/know.py check"
fi

# New agents/skills from teammates
[[ -n "$REPO" && "$REPO" != "$WS" && -e "$REPO/.git" ]] && "$WS/scripts/sync.sh" "$REPO" >/dev/null 2>&1 && say "share: agents/skills synced into $REPO"
exit 0
