---
title: Weekly reports — {{TRACK}}
tags: [report, weekly, status, index]
updated: {{TODAY}}
status: active
---

**TL;DR:** One file per week, `<year>-W<week>.md` (ISO week, Monday–Sunday), **newest at the end of the list**. This is the project status readable on the workspace remote without Claude Code.

| Each file contains | |
|---|---|
| Overall status | 🟢 on track · 🟡 at risk · 🔴 late, with the reason |
| By person | Task, status, work this week, remaining, blockers, last commit |
| Summary | Done this week, next week, MD used / planned, client decisions needed, risks |

- Written by the AI with `/{{PREFIX}}-status report`, or automatically by `/{{PREFIX}}-report` on Fridays (or when last week's file is missing). A rerun in the same week overwrites it.
- Reaches the remote when a dev pushes code (hook) or runs `scripts/share.sh`.
- Do not edit by hand: change the sources (`progress.md`, `log/<TASK>.md`, `plan.md`) and rerun.
- Translations for the client are not stored here (drafts, reviewed before sending).
