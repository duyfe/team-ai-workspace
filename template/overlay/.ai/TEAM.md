# TEAM.md — {{PROJECT}} team context

> Every AI tool of the team reads this file before working (preloaded via `CLAUDE.md`). Keep it **under ~150 lines**; detail lives elsewhere, see `.ai/INDEX.md`.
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

- **Status questions:** `/{{PREFIX}}-status` (or plain words). Without AI: `.ai/tasks/{{TRACK}}/progress.md` and `.ai/reports/weekly/` on the workspace remote. Overall picture: `.ai/PROJECT-STATUS.md` — updated by the AI with `/{{PREFIX}}-status update`, never edited by hand.
- **Features (client requests, new functions):** follow the 8-stage lifecycle `.ai/workflows/lifecycle.md` — 00 `/{{PREFIX}}-req` → 01 `/{{PREFIX}}-define` → 02 `/{{PREFIX}}-plan` (hard gate) → 03 `/{{PREFIX}}-build` → 04 `/{{PREFIX}}-test` → 05 `/{{PREFIX}}-review` (hard gate) → 06 `/{{PREFIX}}-ship` (hard gate) → 07 `/{{PREFIX}}-learn`. Board and gates: `/{{PREFIX}}-flow`. Hard gates are approved only by a named person, never by the AI; no code before Plan is approved.
- **Task status:** only in `.ai/tasks/{{TRACK}}/progress.md` §2; everyone edits only their own task rows; never edit the counts in §1 by hand (`/{{PREFIX}}-status` computes them). Put your name on the task row **before** creating the branch so two people never take the same task (the `post-commit` hook warns when a task is not claimed by you). Keep the "Evidence" cell short (PR + what is left). Two people editing different rows (even adjacent) merge automatically; only the same row conflicts. Task timeline (automatic commits + notes): `.ai/tasks/{{TRACK}}/log/<TASK>.md`.
- **Session notes:** one file per person, `.ai/status/<name>.md` (`STATUS.md` only imports them). `facts.md` and `log/*.md` merge as union on pull (`.gitattributes`), so they rarely conflict.
- **Commits:** branch `feature/<area>-<task-id>` or `[TASK]` in the message → the hook logs it into the task log; pushing code shares the workspace automatically.
- **Reminders for someone else:** `/{{PREFIX}}-status note <TASK> → <name>: …` (written to `log/<TASK>.md`); that person sees it at the top of their `/{{PREFIX}}-status` answers until they write a note on the task.
- **Start of day / after a task changes status:** `{{WS_NAME}}/scripts/share.sh` so machines do not drift apart for long.
- **End of day:** `/{{PREFIX}}-report` — note per task, `status/<name>.md`, daily report; push code to share.
- **Branches & PRs:** `.ai/context/02-team/coding-conventions.md`.
- **What "done" means:** `.ai/context/02-team/definition-of-done.md`.

## 5. Rules for the AI working with the team

1. Look for information in this order: project status → the preloaded summary, for numbers `.ai/PROJECT-STATUS.md` (`/{{PREFIX}}-status`) → `.ai/status/*.md` (via `.ai/STATUS.md`) → `.ai/memory/facts.md` → `.ai/INDEX.md` → open the right file (read its TL;DR first). Never read all of `.ai/`.
2. Code: follow `.ai/rules.md`. Repo structure: `AGENTS.md`, `.ai/context/03-project/codebase-map.md`.
3. Make no assumptions about business rules or client-facing content. Missing information → ask, or state the assumption explicitly.
4. Never commit, push, open PRs or deploy unless asked. Branch names follow "Branch naming" in `AGENTS.md`.
5. Never put secrets (`.env*`, tokens, credentials) into chat, logs, code or documents (`.ai/context/01-org/security-policy.md`).
6. Report real test results: PASS / FAIL / NOT RUN with the reason. Never invent output.
7. Found something non-obvious → one line in `.ai/memory/facts.md`: `- [YYYY-MM-DD] [tag] Finding → what to do (source)`. New document in `.ai/` → frontmatter + TL;DR + one line in `.ai/INDEX.md`. End of a task session → note in `.ai/tasks/{{TRACK}}/log/<TASK>.md` (`/{{PREFIX}}-status note`); general work → your own `.ai/status/<name>.md`.
8. Be brief, prefer tables. Answer in the language the user writes in unless asked otherwise.

## 6. Other context

- <Production environment / deployments need separate approval>
- <Client constraints: client-owned repo, IP allow list, working hours…>
