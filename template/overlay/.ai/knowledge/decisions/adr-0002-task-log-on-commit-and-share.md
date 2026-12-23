---
title: "ADR-0002 — Several devs: task log on commit, share on push"
date: {{TODAY}}
status: accepted
type: process
summary: A post-commit hook logs each commit into log/<TASK>.md and a pre-push hook shares the workspace in the background; data is split into single-writer files and shared tables merge per row.
affects: []   # process decision about the workspace, no code component
tags: [adr, status, git, hook, multi-dev]
---
**TL;DR:** A `post-commit` hook in `{{CODE_REPO}}` logs each commit into the workspace's `log/<TASK>.md` (task ID from branch / message). A `pre-push` hook runs `share.sh` in the background: commit the workspace's `.ai/` → pull --rebase → push. Data is split into single-writer files; tables edited by several people use a row-level merge; `PROJECT-STATUS.md` is generated per machine.

# ADR-0002: Several devs — task log on commit, share on push

- **Date:** {{TODAY}} · **Status:** Accepted · **Decided by:** <Tech Lead>

## Context
Several devs work on separate tasks in parallel. Needed: every commit leaves a trace; others and the manager ask the AI how far a task is and get reports by person. One shared file written by many people at once would conflict.

## Decision
| Data | File | Written by | Shared |
|---|---|---|---|
| Task timeline | `tasks/{{TRACK}}/log/<TASK>.md` | Hook (commits) + owner / AI (notes) | Yes (`merge=union`) |
| Official status | `progress.md` (everyone edits only their task rows) | Task owner | Yes (`merge=table-rows`) |
| Monthly plan | `plan.md` | Lead / CTL | Yes (`merge=table-rows`) |
| Session notes | `status/<name>.md` (`STATUS.md` only imports) | That person | Yes |
| Status snapshot | `PROJECT-STATUS.md` + `PROJECT-STATUS-SUMMARY.md` | `/{{PREFIX}}-status update` on each machine | **No** (gitignored) |
| Weekly report | `reports/weekly/<year>-W<week>.md` | `/{{PREFIX}}-status report` | Yes — readable without AI |

- Task ID: `Task:` trailer → `[A-6]` in the subject → branch suffix `feature/<area>-<task-id>`.
- Hooks never block commits / pushes; `share.sh` runs in the background on push, logging to `.share.log`.
- `share.sh` only auto-commits `overlay/.ai/`; agent / skill / script changes go through review.
- Hooks are inserted as a marked block after the shebang; existing hooks (husky…) keep working.
- Merge driver `table-rows` (`scripts/merge-table-rows.py`): two people editing different rows (even adjacent) merge automatically; only the same row conflicts.

## Rejected options
- Claude Code hooks instead of git hooks: miss commits made outside Claude.
- Pushing after every commit: too many "status" commits, needs the network on every commit.
- Committing logs into the code repo: internal data in the client repo (ADR-0001).

## Consequences
- The workspace needs to be a git repo with a remote for others to see logs (zip mode logs only on your machine).
- An amended commit adds one more row (new hash); commits during rebase / cherry-pick are not logged.
