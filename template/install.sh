#!/usr/bin/env bash
# Install the team AI workspace into a {{CODE_REPO}} checkout (or one of its worktrees).
#   - links  : .ai/  CLAUDE.md  AGENTS.md  → workspace (edits land in the workspace repo)
#   - copies : .claude/agents/*  .claude/skills/*  .claude/launch.json  .agents/skills/* (via scripts/sync.sh)
#   - hooks  : post-commit (log commit into the task log), pre-push (share workspace in background)
#              inserted as a marked block right after the shebang — existing hooks (husky…) keep working
# Existing real files are moved to <workspace>/backups/<timestamp>/ first — never deleted.
# Personal files are left alone: CLAUDE.local.md, .claude/settings.local.json, .claude/worktrees/.
#
# Usage: ./install.sh [repo] [--dry-run] [--no-hooks]     (default repo: ../{{CODE_REPO}})
set -euo pipefail

DRY=0; HOOKS=1; ARGS=()
for a in "$@"; do
  case "$a" in --dry-run) DRY=1 ;; --no-hooks) HOOKS=0 ;; *) ARGS+=("$a") ;; esac
done

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MARK="{{WS_NAME}}"
REPO="$(cd "${ARGS[0]:-$WS/../{{CODE_REPO}}}" && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="$WS/backups/$STAMP"

[[ -d "$REPO/.git" || -f "$REPO/.git" ]] || { echo "Not a git checkout: $REPO" >&2; exit 1; }
[[ "$REPO" != "$WS" ]] || { echo "Target is the workspace itself — pass the code repo path" >&2; exit 1; }

run() { if (( DRY )); then echo "  [dry-run] $*"; else "$@"; fi; }

# The installed paths must not show up in the code repo's git status
for p in .ai CLAUDE.md AGENTS.md .claude .agents; do
  git -C "$REPO" check-ignore -q "$p" || echo "WARNING: $p is not gitignored in $REPO — add it to .git/info/exclude (SETUP.md step 2)"
done

is_windows() { case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) return 0 ;; *) return 1 ;; esac; }
# Git Bash: make real links or fail loudly — never the silent copies MSYS makes by default
if is_windows; then export MSYS=winsymlinks:nativestrict; fi

# Link target → dest; prints the kind made. Symlink first; without symlink rights (Windows without
# Developer Mode) a directory becomes a junction and a file a hard link (no admin needed for either).
# AIW_LINK_MODE=hard forces the fallback (filesystems without symlinks, tests).
make_link() {
  local target="$1" dest="$2"
  if [[ "${AIW_LINK_MODE:-}" != "hard" ]] && ln -s "$target" "$dest" 2>/dev/null; then echo "symlink"; return 0; fi
  if [[ -d "$target" ]]; then
    if is_windows && cmd //c mklink //J "$(cygpath -w "$dest")" "$(cygpath -w "$target")" >/dev/null 2>&1; then echo "junction"; return 0; fi
    ln -s "$target" "$dest" 2>/dev/null && { echo "symlink"; return 0; }
  elif ln "$target" "$dest" 2>/dev/null; then
    echo "hard link — rerun install.sh if an editor replaces the file (doctor.sh tells)"; return 0
  fi
  return 1
}

link() {
  local rel="$1" target="$WS/overlay/$1" dest="$REPO/$1" kind=""
  # -ef: same file / folder through a symlink, junction or hard link
  if [[ -e "$dest" && "$dest" -ef "$target" ]]; then echo "  ok      $rel (already linked)"; return; fi
  if [[ -e "$dest" || -L "$dest" ]]; then
    if [[ -d "$dest" && ! -L "$dest" ]]; then
      echo "  backup  $rel — differences vs workspace:"
      diff -rq "$dest" "$target" 2>/dev/null | grep -v '\.DS_Store' | sed 's/^/            /' | head -20 || true
    elif [[ -f "$dest" && ! -L "$dest" ]] && ! cmp -s "$dest" "$target"; then
      echo "  backup  $rel (content differs from workspace)"
    else
      echo "  backup  $rel"
    fi
    run mkdir -p "$BACKUP/$(dirname "$rel")"
    run mv "$dest" "$BACKUP/$rel"
  fi
  if (( DRY )); then echo "  [dry-run] link $dest → $target"; return; fi
  kind="$(make_link "$target" "$dest")" || { echo "  FAIL    could not link $rel → $target (Windows: enable Developer Mode, or check permissions)" >&2; exit 1; }
  echo "  linked  $rel → $target ($kind)"
}

echo "Installing $WS → $REPO"
link .ai
link CLAUDE.md
link AGENTS.md

install_hook() {
  local name="$1" dir f
  dir="$(cd "$REPO" && mkdir -p "$(git rev-parse --git-path hooks)" && cd "$(git rev-parse --git-path hooks)" && pwd)"   # honours core.hooksPath and worktrees
  f="$dir/$name"
  local block="# >>> $MARK
\"$WS/scripts/hooks/$name\" \"\$@\" </dev/null || true
# <<< $MARK"
  if (( DRY )); then echo "  [dry-run] add $MARK block to $f"; return; fi
  [[ -f "$f" ]] || printf '#!/bin/sh\n' > "$f"
  # Drop an old block (workspace may have moved), then insert after the shebang.
  # Build into a temp file and replace only on success — never truncate an existing hook.
  local tmp="$f.$MARK.tmp"
  if awk -v s="# >>> $MARK" -v e="# <<< $MARK" '$0==s{skip=1} !skip{print} $0==e{skip=0}' "$f" > "$tmp.base" \
     && { head -n 1 "$tmp.base"; printf '%s\n' "$block"; tail -n +2 "$tmp.base"; } > "$tmp" \
     && [[ -s "$tmp" ]]; then
    cat "$tmp" > "$f"     # keep the original inode and permissions
    chmod +x "$f"
  else
    echo "  WARN   could not update $f — left unchanged" >&2
  fi
  rm -f "$tmp" "$tmp.base"
  echo "  hook    $name → $f"
}

if (( HOOKS )); then
  echo "Installing git hooks"
  install_hook post-commit
  install_hook pre-push
fi

echo "Copying agents and skills"
if (( DRY )); then "$WS/scripts/sync.sh" --check "$REPO" || true; else "$WS/scripts/sync.sh" "$REPO"; fi

[[ -d "$BACKUP" ]] && echo "Backups: $BACKUP"
cat <<EOF

Done. Next:
  1. Open your AI tool in $REPO. Claude Code: approve the import prompt for CLAUDE.md (it points outside the repo). Other tools: $WS/docs/09-ai-tools.md.
  2. Check: ask "Read .ai/TEAM.md: who am I in the team?"; {{PREFIX}}-status is listed as a skill.
  3. After 'git pull' in the workspace: $WS/scripts/sync.sh "$REPO"
EOF
