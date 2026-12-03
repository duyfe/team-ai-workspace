#!/usr/bin/env bash
# Copy shared agents and skills from the workspace into a {{CODE_REPO}} checkout.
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

root_skills() {
  local s f
  for s in $ROOT_SKILLS; do
    [[ -d "$SRC/skills/$s" ]] || continue
    (cd "$SRC/skills" && find "$s" -type f ! -name .DS_Store) | while read -r f; do
      case "$1" in
        copy)  cmp -s "$SRC/skills/$f" "$WS/.claude/skills/$f" 2>/dev/null || { mkdir -p "$WS/.claude/skills/$(dirname "$f")"; cp -p "$SRC/skills/$f" "$WS/.claude/skills/$f"; } ;;
        check) cmp -s "$SRC/skills/$f" "$WS/.claude/skills/$f" 2>/dev/null || echo "$f" ;;
      esac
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
    root_skills copy
    echo "sync: $(owned | grep -c . | tr -d ' ') files in $DST"
    ;;
  check)
    while read -r f; do
      [[ -z "$f" || "$f" == launch.json ]] && continue
      if [[ ! -f "$DST/$f" ]]; then report missing "$f"
      elif ! cmp -s "$SRC/$f" "$DST/$f"; then report differs "$f"; fi
    done < <(owned)
    while read -r f; do [[ -n "$f" ]] && report differs "workspace-root .claude/skills/$f"; done < <(root_skills check)
    if (( drift )); then echo "Drift found. Workspace newer → scripts/sync.sh · edited in repo → scripts/sync.sh collect"; exit 1; fi
    echo "check: in sync"
    ;;
  collect)
    n=0
    while read -r f; do
      [[ -z "$f" || "$f" == launch.json ]] && continue
      if [[ -f "$DST/$f" ]] && ! cmp -s "$SRC/$f" "$DST/$f"; then cp -p "$DST/$f" "$SRC/$f"; echo "  collected $f"; n=$((n+1)); fi
    done < <(owned)
    # New skill/agent files created in the repo are not collected automatically
    for d in agents skills; do
      [[ -d "$DST/$d" ]] || continue
      (cd "$DST" && find "$d" -type f ! -name .DS_Store) | LC_ALL=C sort | comm -23 - <(owned) | sed 's/^/  not in workspace (copy manually if shared): /'
    done
    echo "collect: $n file(s) → $SRC. Review with: git -C $WS diff"
    ;;
esac
