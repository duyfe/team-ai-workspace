# Project: {{CODE_REPO}}

> Installed by the `{{WS_NAME}}` repo (symlink). Edit it in the workspace, not in `{{CODE_REPO}}`.
> Shared by every AI tool that reads `AGENTS.md` (Claude Code loads it through `CLAUDE.md`). Keep it short: only what **every** coding task needs; detail lives in `.ai/`, look it up in `.ai/INDEX.md`.

## Team AI workspace — finding and recording information

**Read `.ai/TEAM.md` first**, unless it is already in your context: team, ways of working (§4), rules for finding / recording information, commits, secrets (§5). It is the only source of these rules — they are not repeated here.
Questions about the system (env, URLs, deploy, architecture, past decisions) → `.ai/index/knowledge.md` / `decisions.md` first, rules in `.ai/knowledge/README.md` §4. For coding: find where to change things in `.ai/knowledge/{{CODE_REPO}}/codebase-map.md` before scanning the repo; known traps by tag → `grep "\[<tag>\]" .ai/memory/facts.md`.

**Skills** — the team's commands, each a folder with a `SKILL.md`, in `.agents/skills/` and `.claude/skills/` (same content). When someone types `/{{PREFIX}}-<name>` or `${{PREFIX}}-<name>`, or asks for that work in plain words, use the skill; if your tool does not list it, open its `SKILL.md` and follow it. What they typed after the name is its input.
- Features: `{{PREFIX}}-flow` (board, gates, what is next), then `-req` → `-define` → `-plan` → `-build` → `-test` → `-review` → `-ship` → `-learn`. Daily: `{{PREFIX}}-status` (questions, weekly report, notes), `{{PREFIX}}-report` (end of day).
- Project status in short: `.ai/PROJECT-STATUS-SUMMARY.md`.
- `WS` in the skills = the workspace folder: `realpath .ai/../..`. `$WS/scripts/share.sh` pulls, commits and pushes that workspace's own documents only, never `{{CODE_REPO}}`; if you may not push, skip it and say teammates' latest changes may be missing.
- You never approve a gate, whatever tool you are: `flow.py` records what a named person said.

Branch naming (mandatory, also when an AI or tool creates the branch / worktree; overrides an agent's default branch convention):
- `{{TRACK}}` tasks: `feature/<area>-<task-id>` from `{{BASE_BRANCH}}`, e.g. `feature/auth-A-6`. Other work: `fix/…`, `chore/…`. Source: `.ai/context/02-team/coding-conventions.md` "Git".
- A tool picked a non-conforming name (e.g. `claude/…`, `codex/…`) → propose `git branch -m feature/<area>-<task-id>` before committing / opening a PR. If you still commit on it: add `[<task-id>]` at the end of the subject so the hook logs the task.

Coding rules: `.ai/rules.md` (read before writing / reviewing code).

---

## Repo overview

<!-- TODO: fill in. Keep it under ~60 lines. Example:
```
{{CODE_REPO}}/
├── apps/web/        # Frontend (framework, version)
├── apps/api/        # Backend
├── packages/        # Shared code
└── infra/           # IaC, CI
```
-->

| Folder | Technology | Purpose | Notes |
|---|---|---|---|
| `…` | | | |

## Mandatory rules (summary — full list in `.ai/rules.md`)

- Comments in source code: English.
- No secrets / tokens in code — use environment variables; never read / print `.env*` files.
- <!-- TODO: the 5–10 most important rules of the project -->

## Dev commands

```bash
# TODO: install, run, lint, test, build
```

## Document map

| File | Content |
|---|---|
| `.ai/INDEX.md` | Index of every shared AI document |
| `.ai/rules.md` | Detailed coding rules |
| `.ai/workflows/lifecycle.md` | Feature lifecycle 00–07 and gates — no code for a feature before its Plan is APPROVED |
| `.ai/features/F<NNN>-*/` | Feature documents (SPEC, CONTRACT, PLAN, reports); board: `python3 .ai/scripts/flow.py board` |
| `.ai/tasks/{{TRACK}}/progress.md` | Status of every task — update it when a task moves |
| `.ai/tasks/{{TRACK}}/plan.md` | Who does what each month, budget, milestones |
