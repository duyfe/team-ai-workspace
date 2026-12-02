---
title: Code, Git and PR conventions
tags: [code, git, pr, convention, branch]
updated: {{TODAY}}
status: active
---
**TL;DR:** 1 task = 1 branch `feature/<area>-<task-id>` from `{{BASE_BRANCH}}`, merged via PR, reviewed by someone else. Comments in English. Hot files are edited only by their owner. Mention AI use in the PR description.

# Code, Git and PR conventions

## Code
- Full rules: `.ai/rules.md`. Quick summary: `AGENTS.md`.
- Comments in source code: **English**.
- Run lint / tests (`<command>`) before reporting done.

## Git
- Branch: `feature/<area>-<task-id>` from `{{BASE_BRANCH}}`. Other work: `fix/…`, `chore/…` from the matching branch.
- Commits: Conventional Commits with a scope, e.g. `feat(auth): …`, `fix(api): …`.
- **Include the task ID** so the hook logs into the task log (`.ai/tasks/{{TRACK}}/log/<TASK>.md`): a `feature/<area>-<task-id>` branch is enough; on other branches add `[A-6]` at the end of the subject or a `Task: A-6` trailer. No ID → `log/_no-task.md`.
- No AI trailers (`Co-Authored-By`, "Generated with") in commits; mention AI use in the PR description.
- Never force-push shared branches, never rewrite pushed history.

## Hot files & owned files
- Hot file = a file many tasks need to change (shared config, routes, layouts…), each with one owner (`TEAM.md` "Contact when" column).
- Others list "Hot-file entries" in their PR for the owner to add.

## PR
- Template: `.ai/templates/pull-request.md`. Link the report in `runs/` if there is one.
- Reviewers: <rule>.
