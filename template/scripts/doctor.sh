#!/usr/bin/env bash
# Check that the AI workspace is installed correctly in a {{CODE_REPO}} checkout.
# Read-only: changes nothing. Paste the output when asking for help.
# Usage: scripts/doctor.sh [repo]     (default repo: ../{{CODE_REPO}})
set -uo pipefail

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MARK="{{WS_NAME}}"
REPO="$(cd "${1:-$WS/../{{CODE_REPO}}}" 2>/dev/null && pwd)" || { echo "FAIL repo not found: ${1:-$WS/../{{CODE_REPO}}}"; exit 1; }
# Python 3.8+: python3 on macOS / Linux, python on Windows (skips the Store alias stub)
PY=""; for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then PY="$c"; break; fi
done
fail=0; warn=0
ok()   { echo "OK   $*"; }
bad()  { echo "FAIL $*"; fail=$((fail+1)); }
note() { echo "WARN $*"; warn=$((warn+1)); }

echo "workspace: $WS ($(git -C "$WS" rev-parse --short HEAD 2>/dev/null || echo 'not a git repo'))"
echo "repo:      $REPO"

# Placeholders left from the template
if grep -rIl --exclude-dir=.git --exclude-dir=backups '{{[A-Z_]*}}' "$WS" >/dev/null 2>&1; then
  note "template placeholders still present: $(grep -rIl --exclude-dir=.git --exclude-dir=backups '{{[A-Z_]*}}' "$WS" | head -3 | sed "s#$WS/##" | tr '\n' ' ')"
fi

# Links
for p in .ai CLAUDE.md AGENTS.md; do
  t="$WS/overlay/$p"
  if [[ -e "$REPO/$p" && "$REPO/$p" -ef "$t" ]]; then ok "$p linked"     # symlink, junction or hard link
  elif [[ -L "$REPO/$p" ]]; then bad "$p links to $(readlink "$REPO/$p") — run install.sh again"
  elif [[ -e "$REPO/$p" ]]; then bad "$p is a real file/dir (or a broken Windows hard link), not linked — run install.sh"
  else bad "$p missing — run install.sh"; fi
done

# Copied agents / skills
if "$WS/scripts/sync.sh" --check "$REPO" >/dev/null 2>&1; then ok "agents/skills in sync ($(ls "$REPO/.claude/agents" 2>/dev/null | wc -l | tr -d ' ') agents)"
else bad "agents/skills out of sync — run scripts/sync.sh (or 'collect' if you edited them in the repo)"; fi

# Git hooks (task log on commit, share on push)
hookdir="$(cd "$REPO" && cd "$(git rev-parse --git-path hooks)" 2>/dev/null && pwd)"
for h in post-commit pre-push; do
  if grep -q "$WS/scripts/hooks/$h" "$hookdir/$h" 2>/dev/null; then ok "hook $h installed"
  else note "hook $h missing or points elsewhere — run install.sh (task log / share on push will not run)"; fi
done

# Workspace repo
if git -C "$WS" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git -C "$WS" remote get-url origin >/dev/null 2>&1 && ok "workspace remote: $(git -C "$WS" remote get-url origin | sed -E 's#//[^@/]*@#//#')" || note "workspace has no git remote — task logs stay on this machine"
  b="$(git -C "$WS" branch --show-current)"; [[ "$b" == "{{WS_BRANCH}}" ]] && ok "workspace on {{WS_BRANCH}}" || note "workspace on '$b', share.sh only shares from {{WS_BRANCH}}"
else
  note "workspace is not a git repo — task logs and notes stay on this machine (zip mode)"
fi

# Still ignored in the code repo
for p in .ai CLAUDE.md AGENTS.md .claude .agents; do
  git -C "$REPO" check-ignore -q "$p" || note "$p is not ignored in {{CODE_REPO}} — would show in git status (add to .git/info/exclude)"
done

# Tooling
if [[ -n "$(git -C "$WS" config --get merge.table-rows.driver 2>/dev/null)" ]]; then ok "row-level merge for progress.md registered"
elif [[ -n "$PY" ]]; then note "row-level merge for progress.md not registered yet — run scripts/share.sh once"
else note "Python 3.8+ missing — progress.md merges use git's normal merge (adjacent rows may conflict)"; fi
if [[ -n "$PY" ]] && "$PY" "$WS/overlay/.ai/scripts/flow.py" board >/dev/null 2>&1; then ok "feature lifecycle: flow.py runs ($(ls -d "$WS"/overlay/.ai/features/F[0-9]*-* 2>/dev/null | wc -l | tr -d ' ') features)"
else bad "flow.py does not run (python3 >= 3.8 needed) — feature board and gate checks unavailable"; fi
KNOW="$WS/overlay/.ai/scripts/know.py"
if [[ ! -f "$KNOW" ]]; then note "knowledge: know.py missing — update the workspace from the template (aiw sync)"
elif [[ ! -f "$WS/overlay/.ai/knowledge/_meta.yaml" ]]; then note "knowledge: no .ai/knowledge/_meta.yaml yet — move the old layout with 'aiw <project> migrate knowledge'"
elif [[ -z "$PY" ]]; then note "knowledge: Python 3.8+ missing — know.py check / index unavailable"
else
  kout="$("$PY" "$KNOW" check 2>&1)"; krc=$?
  ksum="$(printf '%s\n' "$kout" | tail -1)"
  if (( krc != 0 )); then bad "knowledge: ${ksum} — see: python3 overlay/.ai/scripts/know.py check"
  elif printf '%s\n' "$kout" | grep -q '^WARN'; then note "knowledge: ${ksum} — see: python3 overlay/.ai/scripts/know.py check"
  else ok "knowledge: ${ksum}"; fi
fi
if [[ -f "$REPO/.claude/.ai-workspace-manifest-agents" ]]; then ok "skills also in .agents/skills (AI tools other than Claude Code)"
else note "skills only in .claude/skills — other AI tools may not list them (docs/09-ai-tools.md)"; fi

# >>> project-specific checks (edit for your project, e.g. runtime version, test tools)
# node_v="$(cd "$REPO" && node -v 2>/dev/null)"
# [[ "$node_v" =~ ^v(2[2-9]|[3-9][0-9]) ]] && ok "node $node_v" || bad "node $node_v (need >=22)"
# [[ -d "$REPO/node_modules" ]] && ok "node_modules present" || note "node_modules missing — npm ci"
# <<< project-specific checks

echo "---"
echo "result: $fail fail, $warn warn"
(( fail == 0 ))
