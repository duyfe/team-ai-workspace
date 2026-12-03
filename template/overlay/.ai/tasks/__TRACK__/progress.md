# Progress: {{TRACK}}

> Per-task update dates: `log/<TASK>.md` and `git log`.
> Scope, monthly plan and MD per task: [plan.md](plan.md).
> **This file is the only place where task status is recorded.** Do not mark progress anywhere else.

## How to update

- Symbols: ⬜ not started · 🟡 in progress or partly done · ✅ done · ⛔ dropped · ❓ needs a decision or could not be checked
- Claiming a task: set 🟡 and your name **before creating the branch**. PR merged: set ✅ with the PR number or commit.
- Only mark ✅ when the "Evidence" column has a commit, PR or specific file. Partly done → state what is left.
- **Only edit your own task rows in §2.** Keep the "Evidence / remaining" cell ≤ ~250 characters (PR / commit + what is left + `Details: log/<TASK>.md`). Two people editing **different** rows (even adjacent) are merged automatically by `share.sh` (row-level merge, `.gitattributes`); only edits to **the same** row conflict. No `|` inside cells. Day-by-day progress goes into `log/<TASK>.md` (`/{{PREFIX}}-status note`, `/{{PREFIX}}-report`), not into §6.
- Keep the column order of the §2 tables (`ID | Task | Status | Owner · PR | Evidence`): the `post-commit` hook reads columns 2–4 for the task name, status and owner.
- **Finished tasks are archived:** `python3 .ai/scripts/flow.py archive` moves ✅ / ⛔ rows with no activity for 14 days (feature tasks only once the feature is done) into [progress-archive.md](progress-archive.md) and their logs into `log/archive/`, so this file stays small for every AI session. Counts include them (`flow.py counts`). A new commit on an archived task brings its log back (hook). More work on a finished task: `flow.py reopen <TASK>` (small fix before release) or a new task with `Refs: <TASK>` (`workflows/lifecycle.md` §5).
- Never edit counts by hand: ✅ / 🟡 / ⬜ counts and MD done are computed from §2 by `/{{PREFIX}}-status update` (see `PROJECT-STATUS.md` §1).
- The §6 log only records plan changes: re-estimates, rescheduling, reassignment, tasks added / removed.

---

## 1. Overview

| Group | Tasks | Planned MD |
| ----- | ----: | ---------: |
| A — <group name> | 2 | 1.5 |
| B — <group name> | 1 | 1 |
| **Total** | **3** | **2.5** |

Status per group (✅ / 🟡 / ⬜, MD done): not recorded here — `/{{PREFIX}}-status` computes it from §2 into `PROJECT-STATUS.md` §1.

---

## 2. Task status

### A — <group name>

| ID  | Task | Status | Owner · PR | Evidence / remaining |
| --- | ---- | :----: | ---------- | -------------------- |
| A-1 | <task, starting with a verb> | ⬜ | | |
| A-2 | <task> | ⬜ | | |

### B — <group name>

| ID  | Task | Status | Owner · PR | Evidence / remaining |
| --- | ---- | :----: | ---------- | -------------------- |
| B-1 | <task> | ⬜ | | |

---

## 3. Work outside the task table

<!-- Unplanned work that belongs to no task (hotfixes, client support…), one line each -->

## 4. How to re-measure

<!-- Commands / scripts to recheck the scope (count files, pages, endpoints…) -->

## 5. Decisions

### Open
| # | Question | Who decides | Since | Notes |
|---|---|---|---|---|
| 1 | | | | |

### Decided
| Date | Decision | Decided by | Affected tasks |
|---|---|---|---|

## 6. Plan change log

| Date | Change | Who |
|---|---|---|
| {{TODAY}} | Task table created | |
