#!/usr/bin/env bash
# Create a new team AI workspace for a project from template/.
#
# Usage:
#   ./init.sh <target-dir> [options]
#
# Options (asked interactively when missing and stdin is a terminal; otherwise defaults):
#   --project "Name"        display name of the project              (default: target name)
#   --prefix  pj            command prefix → /pj-status, /pj-report (default: pj)
#   --code-repo acme-web    folder name of the code repo next to the workspace (default: target name without "-ai-workspace")
#   --track   main          slug of the main task track → .ai/tasks/<track>/ (default: main)
#   --base-branch develop   integration branch of the code repo, PR base (default: main)
#   --ws-branch main        branch of the workspace repo that share.sh commits to (default: main)
#   --remote  <git-url>     git URL of the workspace repo, used in SETUP.md (default: placeholder text)
#   --git                   run `git init` in the new workspace (+ add origin when --remote is given). Never commits.
#   --yes                   no prompts, use defaults for anything not given
#
# Example:
#   ./init.sh ~/projects/acme/acme-ai-workspace --project "ACME portal" \
#             --code-repo acme-portal --track phase1 --base-branch develop --git
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TPL="$HERE/template"

die() { echo "init: $*" >&2; exit 1; }

TARGET=""; PROJECT=""; PREFIX=""; CODE_REPO=""; TRACK=""; BASE_BRANCH=""; WS_BRANCH=""; WS_REMOTE=""; GIT=0; YES=0
while (($#)); do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --prefix) PREFIX="${2:-}"; shift 2 ;;
    --code-repo) CODE_REPO="${2:-}"; shift 2 ;;
    --track) TRACK="${2:-}"; shift 2 ;;
    --base-branch) BASE_BRANCH="${2:-}"; shift 2 ;;
    --ws-branch) WS_BRANCH="${2:-}"; shift 2 ;;
    --remote) WS_REMOTE="${2:-}"; shift 2 ;;
    --git) GIT=1; shift ;;
    --yes|-y) YES=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    -*) die "unknown option $1 (see --help)" ;;
    *) [[ -z "$TARGET" ]] || die "only one target dir"; TARGET="$1"; shift ;;
  esac
done
[[ -n "$TARGET" ]] || { sed -n '2,20p' "$0"; exit 1; }
[[ -d "$TPL" ]] || die "template/ not found next to init.sh"
if [[ -e "$TARGET" ]] && [[ -n "$(ls -A "$TARGET" 2>/dev/null)" ]]; then die "$TARGET exists and is not empty"; fi

WS_NAME="$(basename "$TARGET")"
repo_guess="${WS_NAME%-ai-workspace}"; [[ "$repo_guess" != "$WS_NAME" ]] || repo_guess="app"

ask() {  # ask VAR "question" default
  local var="$1" q="$2" def="$3" cur="${!1}"
  if [[ -z "$cur" ]]; then
    if (( ! YES )) && [[ -t 0 ]]; then read -r -p "$q [$def]: " cur || true; fi
    printf -v "$var" '%s' "${cur:-$def}"
  fi
}
ask PROJECT     "Project display name"                      "$WS_NAME"
ask PREFIX      "Command prefix (/<prefix>-status)"         "pj"
ask CODE_REPO   "Code repo folder name (next to workspace)" "$repo_guess"
ask TRACK       "Main task track slug (.ai/tasks/<slug>)"   "main"
ask BASE_BRANCH "Code repo integration branch (PR base)"    "main"
ask WS_BRANCH   "Workspace repo sharing branch"              "main"
ask WS_REMOTE   "Workspace repo git URL (empty if none yet)" "<workspace-repo-git-url>"

[[ "$PREFIX" =~ ^[a-z][a-z0-9-]{0,20}$ ]] || die "prefix '$PREFIX' must be lowercase letters/digits/dash, start with a letter"
[[ "$TRACK" =~ ^[a-z0-9][a-z0-9._-]*$ ]] || die "track '$TRACK' must be a lowercase slug"
[[ "$CODE_REPO" =~ ^[A-Za-z0-9._-]+$ ]] || die "code repo '$CODE_REPO' must be a folder name"
[[ "$PREFIX" != status && "$PREFIX" != report ]] || die "prefix '$PREFIX' would clash with built-in commands"

TODAY="$(date +%Y-%m-%d)"
export PROJECT PREFIX CODE_REPO TRACK BASE_BRANCH WS_BRANCH WS_REMOTE WS_NAME TODAY

echo "Creating $TARGET"
mkdir -p "$TARGET"
TARGET="$(cd "$TARGET" && pwd)"
# Copy the template (dotfiles included), without OS junk
(cd "$TPL" && tar cf - --exclude .DS_Store --exclude .aiw-managed .) | (cd "$TARGET" && tar xf -)

# Rename paths holding __PREFIX__ / __TRACK__ / __CODE_REPO__ (deepest first)
find "$TARGET" -depth \( -name '*__PREFIX__*' -o -name '*__TRACK__*' -o -name '*__CODE_REPO__*' \) | while read -r p; do
  base="$(basename "$p")"; new="${base//__PREFIX__/$PREFIX}"; new="${new//__TRACK__/$TRACK}"; new="${new//__CODE_REPO__/$CODE_REPO}"
  mv "$p" "$(dirname "$p")/$new"
done

# Replace {{TOKENS}} in every text file (values come from the environment: no escaping issues)
find "$TARGET" -type f ! -path '*/.git/*' -print0 | while IFS= read -r -d '' f; do
  grep -Iq . "$f" 2>/dev/null || continue           # skip binary / empty files
  grep -q '{{[A-Z_]*}}' "$f" || continue
  perl -pi -e 's/\{\{(PROJECT|PREFIX|CODE_REPO|TRACK|BASE_BRANCH|WS_BRANCH|WS_REMOTE|WS_NAME|TODAY)\}\}/$ENV{$1}/g' "$f"
done

chmod +x "$TARGET/install.sh" "$TARGET"/scripts/*.sh "$TARGET"/scripts/hooks/* "$TARGET/scripts/merge-table-rows.py" "$TARGET/overlay/.ai/scripts/"*.sh "$TARGET/overlay/.ai/scripts/flow.py" "$TARGET/overlay/.ai/scripts/know.py"

# Skill copy for sessions opened in the workspace itself (sync.sh keeps it up to date later)
mkdir -p "$TARGET/.claude/skills" "$TARGET/.agents/skills"
for s in status flow req define plan ship learn; do for d in .claude .agents; do cp -R "$TARGET/overlay/.claude/skills/$PREFIX-$s" "$TARGET/$d/skills/"; done; done

# First summary (gitignored, per machine) so the @import in CLAUDE.md resolves before the first update
cat > "$TARGET/overlay/.ai/PROJECT-STATUS-SUMMARY.md" <<EOF
# Project status — summary (not generated yet)
> Not generated yet. Run \`/$PREFIX-status update\` so the AI creates \`PROJECT-STATUS.md\` and this summary.
EOF

if (( GIT )); then
  git -C "$TARGET" init -q -b "$WS_BRANCH"
  [[ "$WS_REMOTE" == \<* ]] || git -C "$TARGET" remote add origin "$WS_REMOTE"
  echo "git: initialised on $WS_BRANCH (nothing committed)"
fi

left="$(grep -rIl --exclude-dir=.git '{{[A-Z_]*}}' "$TARGET" || true)"
[[ -z "$left" ]] || echo "WARN placeholders left in: $left"

cat <<EOF

Done: $TARGET
  project=$PROJECT · prefix=/$PREFIX-status, /$PREFIX-report, /$PREFIX-flow (+ req/define/plan/build/test/review/ship/learn) · code repo=../$CODE_REPO · track=tasks/$TRACK · base=$BASE_BRANCH

Next (checklist in $HERE/README.md §"After creating"):
  1. Fill TODO / <…> in: overlay/.ai/TEAM.md, overlay/AGENTS.md, overlay/.ai/rules.md,
     overlay/.ai/context/**, overlay/.ai/tasks/$TRACK/{progress,plan}.md
  2. Review, then commit and push the workspace yourself.
  3. Install into the code repo:  $TARGET/install.sh <path-to-$CODE_REPO> --dry-run
EOF
