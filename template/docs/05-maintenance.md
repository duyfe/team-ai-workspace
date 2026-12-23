# 05 — Maintaining the workspace

Maintainer: <name>. Anyone can propose changes via a PR / MR to the workspace repo.

## What to edit where

| You want to change | Edit | Then |
|---|---|---|
| Documents for the AI (rules, context, playbooks, ADRs) | `overlay/.ai/...` (or `.ai/...` in the code repo — same file) | Commit the workspace |
| An agent | `overlay/.claude/agents/<name>.md` | `scripts/sync.sh <repo>` → commit |
| A skill | `overlay/.claude/skills/<name>/…` | `scripts/sync.sh <repo>` (also fills `.agents/skills/` and the workspace root) → commit. Write for every AI tool: no `$ARGUMENTS`, no tool names; `name` = folder name |
| Agent / skill edited by mistake in `{{CODE_REPO}}/.claude/` | — | `scripts/sync.sh collect <repo>` → review `git diff` → commit |
| `CLAUDE.md`, `AGENTS.md` used in the code repo | `overlay/CLAUDE.md`, `overlay/AGENTS.md` | Commit (linked, no sync needed) |
| Instructions when the workspace is opened directly | Root `AGENTS.md` (`CLAUDE.md` only imports it) | Commit |
| Scripts, hooks | `scripts/…` | Hooks: everyone reruns `install.sh` if paths / names change |
| Project-specific checks in `doctor.sh` | The `# >>> project-specific checks` block | Commit |

Edit scripts / skills / agents on a branch of the workspace and merge into `{{WS_BRANCH}}` (`share.sh` only auto-commits `overlay/.ai/` on `{{WS_BRANCH}}`).

Convention for new documents in `.ai/`: frontmatter (`title`, `tags`, `updated`, `status`) + a `**TL;DR:**` line, then **one line** in `INDEX.md`. Superseded information → `status: superseded`, never deleted silently.

### One source per topic

Each rule / guide is written in full in **one** file; other files only point to it. To change a rule, edit its source, then `grep` its name to make sure no old copy remains.

| Topic | Source for the AI (preloaded / skill) | Source for people |
|---|---|---|
| How the team works: claiming tasks, status, notes, facts, sharing, commits, secrets | `overlay/.ai/TEAM.md` §4–§5 | [02 — Dev guide](02-dev-guide.md), [04 — Status & sync](04-status-and-sync.md) |
| Branch names | `overlay/AGENTS.md` "Branch naming" | `overlay/.ai/context/02-team/coding-conventions.md` |
| Coding rules | `overlay/.ai/rules.md` | — (the AI follows it) |
| Feature lifecycle: stages, gates, approvers, traceability | `overlay/.ai/workflows/lifecycle.md` (+ checks in `overlay/.ai/scripts/flow.py`) | [08 — Feature lifecycle](08-feature-lifecycle.md) |
| Setup | — | [SETUP.md](../SETUP.md) |
| Commands, scripts, options | the matching skill | [06 — Command reference](06-command-reference.md) |
| Common errors | — | [07 — Troubleshooting](07-troubleshooting.md) |
| Maintenance, schedule, releases | — | This file |

### Keep the preloaded part small

Every AI session (and subagent) re-reads the files `@import`ed by `CLAUDE.md` → every character there costs tokens in every session. Preloaded: `AGENTS.md`, `TEAM.md`, `PROJECT-STATUS-SUMMARY.md`. Skill **descriptions** are also loaded in every session (bodies only when the skill runs). `status/<name>.md` is **not** preloaded: its cost grew with the team size, and the summary already has one line per person.

| Preloaded file | Limit | Detail goes to |
|---|---|---|
| `AGENTS.md` | ~150 lines | `.ai/rules.md`, `context/` |
| `TEAM.md` | ~150 lines | Files listed in `INDEX.md` |
| Skill `description:` | ~250 characters, keep the trigger phrases | Skill body |
| `PROJECT-STATUS-SUMMARY.md` | ~2,000 characters, every member included | `PROJECT-STATUS.md` (not preloaded) |

Do not add a new `@import` to `CLAUDE.md` for a file only one kind of work needs — let the AI look it up in `INDEX.md`. Measure: `cd overlay && cat CLAUDE.md AGENTS.md .ai/TEAM.md .ai/PROJECT-STATUS-SUMMARY.md 2>/dev/null | wc -m` (target ≤ ~10,000 characters).

In skills: open large shared files only at the section needed (`lifecycle.md` §n), never "read the whole file once per session"; put deterministic counting in scripts (`flow.py`) instead of having the AI read every log; run expensive agents (Opus) only when the risk calls for it; keep finished work out of hot files (`flow.py archive` for tasks, `--all` for done features on the board).

## Adding project-specific skills / agents

- Add: a file in `overlay/.claude/agents/` or a folder `overlay/.claude/skills/<name>/SKILL.md`, list it in `overlay/.ai/playbooks/README.md`, run `sync.sh`.
- Prefix skill names with `{{PREFIX}}-` so they do not clash with personal skills / plugins.
- Remove: delete it from `overlay/.claude/` (or move it to an `archive/` folder to keep it for reference); `sync.sh` deletes the copy in the repo thanks to its manifest.
- Model: set `model:` in the agent frontmatter according to the team's policy (e.g. Sonnet by default, Opus for security reviews / hard planning).

## Adding another task track

The main track is `tasks/{{TRACK}}/`. For another track (sub-project, large change request): copy the `tasks/{{TRACK}}/` structure to `tasks/<new-track>/` and add it to `INDEX.md`. The hook only logs into the main track (`TRACK` in `scripts/hooks/post-commit`); to change the main track, edit that variable and the `{{TRACK}}` paths in the skills (`grep -rn "tasks/{{TRACK}}" overlay scripts`).

## Releasing a new version to the team

| Sharing via | What to do |
|---|---|
| Git (recommended) | Commit + push. Others get it on `share.sh` / code push; agents / skills are synced automatically |
| From the hub template | In the hub: `bin/aiw sync {{WS_NAME}} --dry-run`, then sync; merge each `<file>.aiw-new`, delete it, sync again; commit + share this workspace |
| Zip (temporary) | Zip the folder without `backups/`, `.git/`, `.share.log`, `runs/*/qa/`; ask recipients to send back their logs / notes before extracting over theirs |

Before releasing: scan for secrets (`grep -rnIE "token|password|secret|AKIA|ghp_|glpat-" overlay`), run `doctor.sh` on your machine.

## Maintenance schedule

| How often | What |
|---|---|
| Weekly | Check `log/_no-task.md` — remind people to add task IDs; check `.share.log` for errors |
| Start of month | Playbook `monthly-start.md`; update the month table in `plan.md` |
| Month end | `scripts/share.sh` then `python3 overlay/.ai/scripts/flow.py archive` (moves finished tasks out of `progress.md`, see `--dry-run` first), share again; fill actual MD; move stable lines from `memory/facts.md` into `knowledge/` or `rules.md`; `python3 overlay/.ai/scripts/know.py status` (ADRs proposed too long, old verifications); trim `status/<name>.md`; `.ai/scripts/gen-codebase-map.sh <dir> 3` (from the code repo root) |
| After a technical decision | `python3 overlay/.ai/scripts/know.py new adr "<title>"` → fill it → `know.py check` (indexed automatically) |
| When Claude Code changes features | Revisit ADR-0001 (copy vs link for agents / skills) |
| Quarterly | Review `context/01-org/*`, `governance/*` |

## Uninstalling from a machine

1. Delete the 3 links in `{{CODE_REPO}}`: `.ai`, `CLAUDE.md`, `AGENTS.md`; restore older files from `{{WS_NAME}}/backups/<timestamp>/` if needed.
2. Delete the files in `.claude/` listed in `.claude/.ai-workspace-manifest`, and those in `.agents/` listed in `.claude/.ai-workspace-manifest-agents`.
3. Open `.git/hooks/post-commit` and `.git/hooks/pre-push` and remove the block between `# >>> {{WS_NAME}}` and `# <<< {{WS_NAME}}`.
