#!/usr/bin/env bash
# Check that the AI workspace is installed correctly in a {{CODE_REPO}} checkout.
# Read-only: changes nothing. Paste the output when asking for help.
# Usage: scripts/doctor.sh [repo]     (default repo: ../{{CODE_REPO}})
set -uo pipefail

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MARK="{{WS_NAME}}"
REPO="$(cd "${1:-$WS/../{{CODE_REPO}}}" 2>/dev/null && pwd)" || { echo "FAIL repo not found: ${1:-$WS/../{{CODE_REPO}}}"; exit 1; }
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
  if [[ -L "$REPO/$p" && "$(readlink "$REPO/$p")" == "$t" ]]; then ok "$p linked"
  elif [[ -L "$REPO/$p" ]]; then bad "$p links to $(readlink "$REPO/$p") — run install.sh again"
  elif [[ -e "$REPO/$p" ]]; then bad "$p is a real file/dir, not linked — run install.sh"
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
for p in .ai CLAUDE.md AGENTS.md .claude; do
  git -C "$REPO" check-ignore -q "$p" || note "$p is not ignored in {{CODE_REPO}} — would show in git status (add to .git/info/exclude)"
done

# Tooling
if [[ -n "$(git -C "$WS" config --get merge.table-rows.driver 2>/dev/null)" ]]; then ok "row-level merge for progress.md registered"
elif command -v python3 >/dev/null 2>&1; then note "row-level merge for progress.md not registered yet — run scripts/share.sh once"
else note "python3 missing — progress.md merges use git's normal merge (adjacent rows may conflict)"; fi
if python3 "$WS/overlay/.ai/scripts/flow.py" board >/dev/null 2>&1; then ok "feature lifecycle: flow.py runs ($(ls -d "$WS"/overlay/.ai/features/F[0-9]*-* 2>/dev/null | wc -l | tr -d ' ') features)"
else bad "flow.py does not run (python3 >= 3.8 needed) — feature board and gate checks unavailable"; fi
if command -v claude >/dev/null 2>&1; then ok "claude $(claude --version 2>/dev/null | head -1)"; else note "claude CLI not on PATH (fine if you use the desktop app)"; fi

# >>> project-specific checks (edit for your project, e.g. runtime version, test tools)
# node_v="$(cd "$REPO" && node -v 2>/dev/null)"
# [[ "$node_v" =~ ^v(2[2-9]|[3-9][0-9]) ]] && ok "node $node_v" || bad "node $node_v (need >=22)"
# [[ -d "$REPO/node_modules" ]] && ok "node_modules present" || note "node_modules missing — npm ci"
# <<< project-specific checks

echo "---"
echo "result: $fail fail, $warn warn"
(( fail == 0 ))
