# TEAM.md — {{PROJECT}} team context

> Every AI tool of the team reads this file before working (Claude Code preloads it; other tools are sent here by `AGENTS.md`). Keep it **under ~150 lines**; detail lives elsewhere, see `.ai/INDEX.md`.
> Last updated: {{TODAY}} by <name> (<what changed>)

## 1. Who the team is

- **Project:** <one-line description> — `<production URL>`, repo `{{CODE_REPO}}`.
- **Current main work:** `{{TRACK}}` — <one-line goal>, milestone <month/year>.
- **Client:** <client name>. Communication via <CTL / PM / BrSE>.
- **Languages:** <internal language> for internal communication and `.ai/` documents; English for code, comments, commits; <language> for client-facing documents.

## 2. Members & roles

| Name  | Git username             | Role     | Owns                  | Contact when                      |
| ----- | ------------------------ | -------- | --------------------- | --------------------------------- |
| An    | `An Nguyen`, `an.nguyen` | FE Dev · Tech Lead | <code area>           | Hot file `<path>`                 |
| Binh  | `binh.tran`              | BE Dev   | <code area>, CI/CD    | Hot file `.github/**`             |
| Chi   | —                        | CTL / PM | Management, client communication, testing, acceptance | Scope, client feedback, priorities |

Git username = the value of `git config user.name` (or the author name in `git log`), each alias in backticks. The AI uses this column to know who is asking (`/{{PREFIX}}-status`) and to attribute commits; the `post-commit` hook uses it for task ownership warnings. No match → ask, do not guess. New machine / alias → add it here.

Monthly assignments: `.ai/tasks/{{TRACK}}/plan.md`. Budget: <e.g. at most N MD/month>.

## 3. Running work

| Work      | Status                    | Detailed context                                                              |
| --------- | ------------------------- | ----------------------------------------------------------------------------- |
| {{TRACK}} | In progress (<from>–<to>) | `.ai/context/03-project/project-brief.md`, `.ai/tasks/{{TRACK}}/progress.md`  |

## 4. How the team works

- **Status:** ask `/{{PREFIX}}-status`. `PROJECT-STATUS.md` is written only by `/{{PREFIX}}-status update`. Without AI: `progress.md`, `.ai/reports/weekly/` on the workspace remote.
- **Features** (client requests, new functions): 8-stage lifecycle `.ai/workflows/lifecycle.md` — `/{{PREFIX}}-req` → `-define` → `-plan` (hard gate) → `-build` → `-test` → `-review` (hard gate) → `-ship` (hard gate) → `-learn`; board, gates, `next`: `/{{PREFIX}}-flow`. Size first: bug / chore / migration task = normal task (no feature); small feature = `lite` (4 touches, 2 approvals); client feature = `full` (`lifecycle.md` §6). Hard gates are approved only by a named person, never the AI; no code before Plan is approved.
- **Task status:** only `.ai/tasks/{{TRACK}}/progress.md` §2, only your own rows, never the §1 counts. Put your name + 🟡 on the row **before** creating the branch. "Evidence" ≤ ~250 characters (PR + what is left). Timeline: `log/<TASK>.md` (commits by the hook + notes). Finished tasks are archived (`progress-archive.md`, `log/archive/`) and read only when someone asks about them. More work on a finished task: small fix before release → `flow.py reopen <TASK>`; otherwise a new task with `Refs: <TASK>` (`lifecycle.md` §5). Merge rules: `docs/04-status-and-sync.md`.
- **Session notes:** your own `.ai/status/<name>.md` (written by `/{{PREFIX}}-report`; not preloaded — read through `/{{PREFIX}}-status`).
- **Commits:** branch `feature/<area>-<task-id>`, or `[TASK]` / trailer `Task: <id>` → logged by the hook. Pushing code shares the workspace.
- **Reminders:** `/{{PREFIX}}-status note <TASK> → <name>: …`.
- **Day:** start → `{{WS_NAME}}/scripts/share.sh`; end → `/{{PREFIX}}-report`. Branches & PRs: `.ai/context/02-team/coding-conventions.md`; done: `.ai/context/02-team/definition-of-done.md`.

## 5. Rules for the AI working with the team

1. Look for information in this order: project status → the preloaded summary, for numbers `.ai/PROJECT-STATUS.md` (`/{{PREFIX}}-status`) → `.ai/status/<name>.md` (only when needed) → `.ai/memory/facts.md` → `.ai/INDEX.md` → open the right file (read its TL;DR first). Never read all of `.ai/`.
2. System knowledge (architecture, env, deploy, decisions): `.ai/index/knowledge.md` / `decisions.md` first, then the one file it points to; say its verification status (`.ai/knowledge/README.md` §4). Code: follow `.ai/rules.md`. Repo structure: `AGENTS.md`, `.ai/knowledge/{{CODE_REPO}}/codebase-map.md`.
3. Make no assumptions about business rules or client-facing content. Missing information → ask, or state the assumption explicitly.
4. Never commit, push, open PRs or deploy unless asked. Branch names follow "Branch naming" in `AGENTS.md`.
5. Never put secrets (`.env*`, tokens, credentials) into chat, logs, code or documents (`.ai/context/01-org/security-policy.md`).
6. Report real test results: PASS / FAIL / NOT RUN with the reason. Never invent output.
7. Found something non-obvious → one line in `.ai/memory/facts.md`: `- [YYYY-MM-DD] [tag] Finding → what to do (source)`. New document in `.ai/` → frontmatter + TL;DR + one line in `.ai/INDEX.md`; in `.ai/knowledge/` → `know.py new` (indexed automatically, `know.py check` must pass). Never mark knowledge `verified` yourself (`know.py verify` only when that person says so). End of a task session → note in `.ai/tasks/{{TRACK}}/log/<TASK>.md` (`/{{PREFIX}}-status note`); general work → your own `.ai/status/<name>.md`.
8. Be brief, prefer tables. Answer in the language the user writes in unless asked otherwise.

## 6. Other context

- <Production environment / deployments need separate approval>
- <Client constraints: client-owned repo, IP allow list, working hours…>
