---
name: aiw-sync
description: Bring template updates (scripts, skills, flow.py, lifecycle) into project workspaces with aiw sync — untouched files updated, customized files get <file>.aiw-new to merge by hand; and tool updates from the aiw upstream into the team repo (aiw upgrade). Use for "update the workspaces", "sync template", "merge the .aiw-new files", "upgrade aiw".
argument-hint: '[project]'
---

# /aiw-sync $ARGUMENTS

1. Tool updates first when the user asks to upgrade: `bin/aiw upgrade` prints the git commands — the user runs them.
2. `bin/aiw <project> sync --dry-run` (or `bin/aiw sync --dry-run` for every project) and show the plan: `add` / `update` (safe), `conflict` (customized + template changed → `.aiw-new`), `delete`, `orphan` (removed from the template, customized here — left alone).
3. Uncommitted changes in the project workspace (`git -C $(bin/aiw <project> path) status`) → ask first, so the sync stays a separate commit.
4. Run without `--dry-run` once the user agrees.
5. For each `<file>.aiw-new`: summarize the diff, merge what the user wants (keep project customizations), delete the `.aiw-new`, run `bin/aiw <project> sync` again so the merge is recorded.
6. The user reviews, commits and shares (`bin/aiw <project> share`); never commit / push yourself unless asked.
