---
title: Playbook — starting each month
tags: [playbook, monthly, plan]
updated: {{TODAY}}
status: active
---
**TL;DR:** Check the month table in `plan.md`, finish 🟡 tasks first, check branches, then brief the AI with the prompt below.

# Playbook — starting each month (~15 minutes)

1. `scripts/share.sh` (get the latest workspace), then `/{{PREFIX}}-status update` and `/{{PREFIX}}-status` to see the month's picture.
2. Open `.ai/tasks/{{TRACK}}/plan.md` (current month table) and `progress.md` (unfinished 🟡 tasks).
3. `git status` is clean; local branches are not far ahead of the remote.
4. Brief your AI tool:

```text
Read .ai/TEAM.md, .ai/status/*.md, .ai/tasks/{{TRACK}}/plan.md and progress.md.
I am <name>. List my tasks for month MM/YYYY in the order and dependencies of the table,
and which tasks are blocked and by whom. Do nothing yet, wait for me to choose.
```

Month end: update `progress.md`, record actual MD in the table at the end of `plan.md` (`/{{PREFIX}}-report` reminds you in the last 2 working days) and in `.ai/retros/metrics.md`.
