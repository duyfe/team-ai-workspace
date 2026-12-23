---
name: {{PREFIX}}-status
description: For {{PROJECT}} project status from the AI workspace — task / person progress, MD vs budget, milestones, risks, features by stage, client waits. Modes — update (refresh PROJECT-STATUS), report (weekly), note <TASK>. Use for "how are we doing", "who is doing what".
argument-hint: '[update | report | note <TASK> <text> | question]'
---

# /{{PREFIX}}-status

The AI workspace stores the project's information and status so anyone can ask the AI instead of reading files. You keep `PROJECT-STATUS.md` correct and answer from it. Answer in the language the user writes in.

## 0. Locate the workspace

- `AI=.ai` when `.ai/TEAM.md` exists (session in `{{CODE_REPO}}`). In a git worktree `.ai` may be missing: use `<main checkout>/.ai` (`git rev-parse --path-format=absolute --git-common-dir`, its parent).
- `AI=overlay/.ai` when `overlay/.ai/TEAM.md` exists (session opened in `{{WS_NAME}}`, e.g. the CTL).
- Neither → say the workspace is not installed and point to `SETUP.md` of `{{WS_NAME}}`.
- `WS` = the workspace root (`realpath $AI/../..`).
- `PY` = `python3` (macOS / Linux) or `py -3` (Windows) — for `$AI/scripts/flow.py`.
- `T=$AI/tasks/{{TRACK}}` (the main track). Other folders under `$AI/tasks/` are extra tracks: include them only when asked or when they have 🟡 rows.
- `PROJECT-STATUS.md` is a per-machine snapshot (gitignored, so teammates never conflict on it). Missing → run **update** first (create it with the layout in §3), then answer.
- `PROJECT-STATUS-SUMMARY.md` (also gitignored) is the short version meant for every session (`CLAUDE.md` loads it; other tools read it when asked about status). It is written only by **update** (§3) and is never enough to answer from: always read the full `PROJECT-STATUS.md`.
- Workspace is a git repo with a remote and the question is about current status → run `$WS/scripts/share.sh` first so teammates' latest logs are included; if it fails, say the answer may be behind.

Sources, in order of authority (they win over `PROJECT-STATUS.md` when they disagree):

| Source | Owns |
|---|---|
| `$T/progress.md` | Status of **active** tasks (§2), open decisions (§5), plan change log (§6) |
| `$PY $AI/scripts/flow.py counts --json` | Task counts per group **including finished tasks archived** in `$T/progress-archive.md`, and the IDs of ✅ tasks — never read the archive file for counts |
| `$T/plan.md` | Who does what each month, MD plan and actuals, milestones, out-of-scope |
| `$T/log/<TASK>.md` | Per-task timeline: commits (written by the post-commit hook) + notes from the dev / AI (state, what is left, blockers) |
| `$T/runs/<name>/report.md` | Results of long runs (skills, analyses) |
| `$AI/status/<name>.md` (one file per person, imported by `$AI/STATUS.md`) | Latest sessions: done / in progress / blocked |
| `$AI/features/F<NNN>-*/STATE.md` via `$PY $AI/scripts/flow.py board --json` / `show F<NNN>` | Feature lifecycle: stage, gate log, waiting approvals (process: `$AI/workflows/lifecycle.md`) |
| `$AI/TEAM.md` | People, roles, git aliases |
| `git log` of `{{CODE_REPO}}` (only when the session is in the repo) | What actually landed |

## 1. Who is asking

`git config user.name` (or the name the user gives) → row in `$AI/TEAM.md` (column "Git username") → role. Unknown → answer the general view and say which role views exist.

| Role | Lead with | Language |
|---|---|---|
| CTL / PM / manager | Milestone this month and whether it is on track, % done, MD used vs plan, risks, items waiting for the client, what to tell the client | Plain, no code terms; offer a draft in the client's language when asked |
| Dev | My tasks this month in order, what blocks me (dependencies, hot files, waiting reviews), ❓ items in run reports | Technical, file/task IDs |
| BE / infra | BE / infra tasks and dates, pending changes touching their hot files | Technical |

**Handoff notes (reminders).** A note line `- [date] <A> → <B>: …` in the "Notes" section of `$T/log/<TASK>.md` is a message from A to B. When B asks anything (any mode, including `update` and `report`), scan the logs and list at the very top, under "📌 Reminders for <B>", every such note addressed to B that B has not answered yet: B has no own note (`- [date] <B>: …`) in that log dated on or after it, and the task is not ✅. Show date, sender, task, the note text. Do not mark it answered yourself; it clears when B writes a note on the task (`/{{PREFIX}}-status note`, `/{{PREFIX}}-report`). To leave one: `/{{PREFIX}}-status note <TASK> → <B>: <text>`.

**Month-end MD.** In the last 2 working days of a month, if that month's row in the "Month-end actuals" table of `plan.md` has no actual MD for the asker (dev / BE), add one line under the handoff notes: "📌 Month end: record your actual MD (`/{{PREFIX}}-report`)".

## 2. Mode: answer (default, read-only)

1. Read the full `$AI/PROJECT-STATUS.md` (the preloaded summary is not enough). Answer from it when it covers the question.
2. Need detail or a specific task / person → open only the matching source section.
   - "How far is task X?" → progress row of X + `log/X.md`. Not in `progress.md` → it is finished and archived: `grep "^| X |" $T/progress-archive.md` + `$T/log/archive/X.md` (read archived files only for such a question) (latest note first, then last commits: date, who, what) + related run reports. Answer: status · done · remaining · blocked · last commit (date, who) · sources.
   - "Where is feature F<NNN> / the login feature?" → `$PY $AI/scripts/flow.py show F<NNN>`: stage, gate log, ❌ items blocking the gate, who must act next.
   - "What is <person> working on?" → tasks assigned in `plan.md` for the current month + logs where that person committed in the last 7 days + their `status/<name>.md`.
3. Every answer ends with `Sources:` the files used and their "updated" date.
4. Staleness check — say so in one line and suggest `/{{PREFIX}}-status update` when:
   - `PROJECT-STATUS.md` `updated` is more than 7 days old, or
   - a source has a newer date than it (log line, status entry, run report, git commit).
5. Never invent numbers. Missing → "no data yet" and which file should hold it. Do not edit files in this mode.

## 3. Mode: update

Recompute `$AI/PROJECT-STATUS.md` section by section from the sources. Keep its structure and frontmatter (`updated`, `sources` with dates / commit). Missing file → create it with this layout:

```
---
title: Project status — {{TRACK}}
tags: [status, progress, budget, risk, dashboard]
updated: <YYYY-MM-DD>
status: active
sources:
  progress: <path> (<latest change>)
  plan: <path> (<latest change>)
  logs: <path> (<latest notes / commits>)
  status: <files and dates>
  git: <branch @ commit, when available>
---
**TL;DR:** <3–5 lines>

# Project status — {{TRACK}}

> **Managed by the AI.** Updated with `/{{PREFIX}}-status update`. Do not edit numbers by hand — fix the sources and rerun. Each machine generates its own copy (not committed).

## 1. Overview
## 1b. Features by stage
## 2. This month / next month
## 3. By person
## 4. Decisions needed
## 5. Risks
## 6. Recent
## 7. Data reliability
```

| Section | Rule |
|---|---|
| 1 Overview | Task counts from `flow.py counts --json` (active §2 rows + archived rows, ✅ 🟡 ❓ ⛔ ⬜), total and per group; MD done uses its `done_ids` — progress §1 only holds the plan (task count, MD plan per group), never counts; MD done by plan = sum of the `plan.md` "Monthly assignments" MD of ✅ tasks, per group; MD actual from the `plan.md` actuals table; current month and milestone from `plan.md`; runs = folders in `runs/` with `report.md` |
| 1b Features by stage | `flow.py board --json`: one row per open feature (ID, title, stage → next gate, owner, tasks ✅/total, updated, ⚠ stale); then counts per stage; then **waiting for approval** = features at `plan` / `review` / `ship` whose `flow.py check` is green (name who must approve, `lifecycle.md` §2.3); waiting on client = stage `requirement` with `Client confirmed: pending`. Copy waiting items into §4 |
| 2 This month / next month | Current and next month rows of the `plan.md` assignment table and milestones |
| 3 By person | Every member of `TEAM.md`: plan rows + task logs (last commit, latest note) + 🟡 rows in progress + `status/<name>.md`; unanswered handoff notes (§1) addressed to the person go into "Waiting on" |
| 4 Decisions needed | progress §5 "Open" + ADRs with status proposed (`.ai/index/decisions.md` / `know.py status`) + "Blockers / decisions needed" in every `status/*.md` + ❓ items in run reports. Number them (#1, #2…) and keep numbers stable; remove items resolved in a source |
| 5 Risks | Keep existing rows (Level: High / Medium / Low), update signals (MD actual vs plan, 🟡 tasks without update for 5+ working days, slipping milestones); add new ones from sources |
| 6 Recent | Last 5 working days from active task logs `$T/log/*.md` (never `log/archive/`; commits + notes), progress §6, `status/*.md`, run reports; at most ~10 rows, one row per task per day |
| 7 Data reliability | More than ~20 ✅ / ⛔ rows still in progress §2 → suggest `$PY $AI/scripts/flow.py archive` (maintainer, after `share.sh`). Contradictions between sources (stale headers, counts that do not add up, plan vs TEAM.md, tasks committed but not claimed) |

Then rewrite `$AI/PROJECT-STATUS-SUMMARY.md` from the new `PROJECT-STATUS.md` (no other source). It is loaded into every session so that anyone sees at a glance the project status, each member's progress and what the team is waiting on. Keep it **≤ ~2,000 characters**, no frontmatter, no tables; drop detail, never drop a member:

```
# Project status — summary (<updated>)
> Short version generated by `/{{PREFIX}}-status update`. Detail, numbers, sources: `.ai/PROJECT-STATUS.md` (ask `/{{PREFIX}}-status`). Never answer status questions from this file alone.

**Project:** ✅ x / N · 🟡 … · MD done by plan x / y · milestone …
**This month** (<month>): <milestone, on track or not, 1 line>
**Features:** <n open: x define · y plan · … · waiting approval: F012 plan (Tech Lead), …>

**Each person** (doing → next · waiting on):
- <Person> (<role>): <current task(s) + status> → <next> · waiting: <blocker or "—">   (every member of TEAM.md, even with no activity: "no activity yet")

**Unanswered reminders:** <B> ← <A> (<TASK>): <short>   (omit the line when none)
**Decisions needed:** <top 3 open items, ≤ 1 line each, with §4 #>
**High risks:** <only "High" rows, 1 line each; omit when none>
**Recent:** <2–3 most important events of the last working days, 1 line>
```

Rules:
- Only write `PROJECT-STATUS.md` and `PROJECT-STATUS-SUMMARY.md`. Do not edit `progress.md` (not even its §1), `plan.md` or other sources — list what they should fix in §7.
- After writing, tell the user in 3–5 lines what changed (numbers, new risks, resolved decisions).

## 4. Mode: report

Weekly report from `PROJECT-STATUS.md` (run update first if stale). Covers one ISO week (Monday–Sunday), see "Save" below:

```
## Weekly report <YYYY-MM-DD> — {{PROJECT}} {{TRACK}}
Status: 🟢 on track | 🟡 at risk | 🔴 late — one-sentence reason
By person:
| Person | Task | Status | This week (commits / main work) | Remaining | Blocked | Last commit |
Features (ID · stage at start → now of the week · gates passed / rejected this week · waiting approval) · Done this week · Next week · MD used / month plan · Client decisions needed · Risks
```

A task with no commit and no note for 5+ working days while 🟡 → flag it "no update" (do not guess progress).

For the CTL / PM, add a draft in the client's language below the report when asked; mark it "draft — review before sending".

**Save.** `PROJECT-STATUS.md` is per machine and never reaches the remote, so the weekly report is the status people read without an AI tool. After showing it, write the report (not the translated draft) to `$AI/reports/weekly/<YYYY>-W<ww>.md` — ISO week of the reported week (`date +%G-W%V`; Monday–Thursday → the previous week, it is a report of a finished week; Friday or later → the current week). Run `$WS/scripts/share.sh` first so you do not overwrite a teammate's newer copy; the file exists → replace it (one file per week, latest wins). File layout:

```
---
title: Weekly report <YYYY>-W<ww> (<dd/mm>–<dd/mm>)
tags: [report, weekly, status]
updated: <YYYY-MM-DD>
author: <name> (+ AI)
sources: PROJECT-STATUS.md <updated>, progress.md, plan.md, log/ (<last commit date>)
---
<report above, starting from "## Weekly report">
```

Then say: the file reaches the remote on the next code push (pre-push hook) or `scripts/share.sh`. Write nothing else in report mode.

## 5. Mode: note (dev records progress)

`/{{PREFIX}}-status note <TASK> <text>` or "record the status of A-6: …" → add a dated line at the top of the "Notes" section of `$T/log/<TASK>.md`. Task finished and archived (row only in `$T/progress-archive.md`, log in `$T/log/archive/`): the note says work restarts → ask whether it is a small fix before release (`$PY $AI/scripts/flow.py reopen <TASK> --by <name> --note …`) or new work (new task, `Refs: <TASK>` — `lifecycle.md` §5); otherwise append the note to `$T/log/archive/<TASK>.md` and leave the archive row alone. Never create a second log for an archived task (create the file with the same layout as the hook if missing: `# <TASK> — <task name>`, header quote lines, `## Notes`, `## Commits` table):
`- [YYYY-MM-DD] <name>: <status> · done … · remaining … · blocked …`
A note for another person (`→ <B>: …`, "remind Binh …") → `- [YYYY-MM-DD] <name> → <B>: <status> · <text>`; it is shown to B as a handoff note (§1).
Also offer this at the end of a work session on a task. If the task status changes (🟡 → ✅), update only its §2 row in `progress.md` (not §1, not §6). Then remind: the note reaches teammates on the next `git push` of code (pre-push hook) or `scripts/share.sh`.
