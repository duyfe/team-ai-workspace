---
name: aiw-status
description: Overview of every project in this aiw team repo, or one project in detail — git state, template version, features by stage, approvals waiting, tasks, knowledge freshness. Use for "all my projects", "which project needs me", "status of shop".
argument-hint: '[project]'
---

# /aiw-status $ARGUMENTS

1. No project → `bin/aiw status --json`; a project → `bin/aiw <project> status --json` (and `bin/aiw <project> flow board` for features).
2. Answer in the user's language, lead with what needs a person: approvals waiting (who), projects with unpushed or uncommitted work, projects behind the template or with `.aiw-new` files, stale knowledge index. Then one line per project: features open by stage, tasks done / all.
3. Never mix two projects' data in one answer unless the user asked for the overview. Read-only: change nothing.
