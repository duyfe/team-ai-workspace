#!/usr/bin/env bash
# Copy shared agents and skills from the workspace into a {{CODE_REPO}} checkout.
# Skills go to two places: .claude/skills (Claude Code) and .agents/skills (the shared location other AI
# tools read). The second copy is made only when git ignores it in the repo, so it never shows in git status.
# Agents/skills are copied (not linked): loading symlinked .claude/agents or .claude/skills
# directories is not documented by Claude Code (ADR-0001).
#
# Usage:
#   scripts/sync.sh [repo]            copy workspace → repo (default repo: ../{{CODE_REPO}})
#   scripts/sync.sh --check [repo]    list drift, exit 1 if any (no changes)
#   scripts/sync.sh collect [repo]    copy files edited in the repo back into the workspace
set -euo pipefail

MODE=sync
case "${1:-}" in --check) MODE=check; shift ;; collect) MODE=collect; shift ;; esac

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "${1:-$WS/../{{CODE_REPO}}}" && pwd)"
SRC="$WS/overlay/.claude"
DST="$REPO/.claude"
MANIFEST="$DST/.ai-workspace-manifest"
AGENTS_DST="$REPO/.agents"
AGENTS_MANIFEST="$DST/.ai-workspace-manifest-agents"
# Skills also copied to the workspace root, for sessions opened in the workspace itself (manager / CTL)
ROOT_SKILLS="{{PREFIX}}-status {{PREFIX}}-flow {{PREFIX}}-req {{PREFIX}}-define {{PREFIX}}-plan {{PREFIX}}-ship {{PREFIX}}-learn"

[[ -d "$REPO/.git" || -f "$REPO/.git" ]] || { echo "Not a git checkout: $REPO" >&2; exit 1; }

# Files the workspace owns, relative to .claude/
owned() {
  {
    for d in agents skills; do [[ -d "$SRC/$d" ]] && (cd "$SRC" && find "$d" -type f ! -name .DS_Store ! -name .gitkeep); done
    [[ -f "$SRC/launch.json" ]] && echo launch.json || true
  } | LC_ALL=C sort
}

owned_skills() { owned | grep '^skills/' || true; }

# .agents/ is used when a previous sync filled it, or when git ignores every file we would put there
use_agents() {
  [[ -f "$AGENTS_MANIFEST" ]] && return 0
  local want got
  want="$(owned_skills | grep -c . || true)"
  got="$(owned_skills | sed 's#^#.agents/#' | git -C "$REPO" check-ignore --stdin 2>/dev/null | grep -c . || true)"
  [[ "$want" == "$got" ]]
}

root_skills() {
  local s f d
  for s in $ROOT_SKILLS; do
    [[ -d "$SRC/skills/$s" ]] || continue
    (cd "$SRC/skills" && find "$s" -type f ! -name .DS_Store) | while read -r f; do
      for d in .claude .agents; do
        case "$1" in
          copy)  cmp -s "$SRC/skills/$f" "$WS/$d/skills/$f" 2>/dev/null || { mkdir -p "$WS/$d/skills/$(dirname "$f")"; cp -p "$SRC/skills/$f" "$WS/$d/skills/$f"; } ;;
          check) cmp -s "$SRC/skills/$f" "$WS/$d/skills/$f" 2>/dev/null || echo "$d/skills/$f" ;;
        esac
      done
    done
  done
}

drift=0
report() { echo "  $1 $2"; drift=1; }

case "$MODE" in
  sync)
    mkdir -p "$DST"
    # Remove files a previous sync installed that the workspace no longer has
    if [[ -f "$MANIFEST" ]]; then
      comm -23 <(LC_ALL=C sort "$MANIFEST") <(owned) | while read -r f; do
        # never remove launch.json: it may hold personal edits
        [[ -n "$f" && "$f" != launch.json && -f "$DST/$f" ]] && { rm "$DST/$f"; echo "  removed $f"; } || true
      done
    fi
    # Drop folders left empty by removed / renamed skills
    find "$DST/agents" "$DST/skills" -mindepth 1 -type d -empty -delete 2>/dev/null || true
    while read -r f; do
      [[ -n "$f" ]] || continue
      # launch.json is personal once it exists: only install when missing
      if [[ "$f" == launch.json && -f "$DST/$f" ]]; then continue; fi
      if [[ ! -f "$DST/$f" ]] || ! cmp -s "$SRC/$f" "$DST/$f"; then
        mkdir -p "$DST/$(dirname "$f")"
        cp -p "$SRC/$f" "$DST/$f"
        echo "  copied $f"
      fi
    done < <(owned)
    owned > "$MANIFEST"
    if use_agents; then
      if [[ -f "$AGENTS_MANIFEST" ]]; then
        comm -23 <(LC_ALL=C sort "$AGENTS_MANIFEST") <(owned_skills) | while read -r f; do
          [[ -n "$f" && -f "$AGENTS_DST/$f" ]] && { rm "$AGENTS_DST/$f"; echo "  removed .agents/$f"; } || true
        done
        find "$AGENTS_DST/skills" -mindepth 1 -type d -empty -delete 2>/dev/null || true
      fi
      while read -r f; do
        [[ -n "$f" ]] || continue
        cmp -s "$SRC/$f" "$AGENTS_DST/$f" 2>/dev/null || { mkdir -p "$AGENTS_DST/$(dirname "$f")"; cp -p "$SRC/$f" "$AGENTS_DST/$f"; echo "  copied .agents/$f"; }
      done < <(owned_skills)
      owned_skills > "$AGENTS_MANIFEST"
    else
      echo "  skipped .agents/skills (for AI tools other than Claude Code): git does not ignore .agents in $REPO."
      echo "          To add it: echo .agents >> \"$(cd "$REPO" && cd "$(git rev-parse --git-common-dir)" && pwd)/info/exclude\" — then run sync.sh again"
    fi
    root_skills copy
    echo "sync: $(owned | grep -c . | tr -d ' ') files in $DST"
    ;;
  check)
    while read -r f; do
      [[ -z "$f" || "$f" == launch.json ]] && continue
      if [[ ! -f "$DST/$f" ]]; then report missing "$f"
      elif ! cmp -s "$SRC/$f" "$DST/$f"; then report differs "$f"; fi
    done < <(owned)
    if use_agents; then
      while read -r f; do
        [[ -z "$f" ]] && continue
        if [[ ! -f "$AGENTS_DST/$f" ]]; then report missing ".agents/$f"
        elif ! cmp -s "$SRC/$f" "$AGENTS_DST/$f"; then report differs ".agents/$f"; fi
      done < <(owned_skills)
    fi
    while read -r f; do [[ -n "$f" ]] && report differs "workspace-root $f"; done < <(root_skills check)
    if (( drift )); then echo "Drift found. Workspace newer → scripts/sync.sh · edited in repo → scripts/sync.sh collect"; exit 1; fi
    echo "check: in sync"
    ;;
  collect)
    n=0
    while read -r f; do
      [[ -z "$f" || "$f" == launch.json ]] && continue
      a=0; b=0   # edited in .claude/ · edited in .agents/
      if [[ -f "$DST/$f" ]] && ! cmp -s "$SRC/$f" "$DST/$f"; then a=1; fi
      if [[ -f "$AGENTS_MANIFEST" && "$f" == skills/* && -f "$AGENTS_DST/$f" ]] && ! cmp -s "$SRC/$f" "$AGENTS_DST/$f"; then b=1; fi
      if (( a && b )) && ! cmp -s "$DST/$f" "$AGENTS_DST/$f"; then
        echo "  NOT collected $f — edited differently in .claude/ and .agents/: merge by hand"; continue
      fi
      if (( a )); then cp -p "$DST/$f" "$SRC/$f"; elif (( b )); then cp -p "$AGENTS_DST/$f" "$SRC/$f"; else continue; fi
      echo "  collected $f"; n=$((n+1))
    done < <(owned)
    # New skill/agent files created in the repo are not collected automatically
    for d in agents skills; do
      [[ -d "$DST/$d" ]] || continue
      (cd "$DST" && find "$d" -type f ! -name .DS_Store) | LC_ALL=C sort | comm -23 - <(owned) | sed 's/^/  not in workspace (copy manually if shared): /'
    done
    echo "collect: $n file(s) → $SRC. Review with: git -C $WS diff"
    ;;
esac
