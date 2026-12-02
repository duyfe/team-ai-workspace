---
name: {{PREFIX}}-report
description: End-of-day wrap-up for a {{PROJECT}} dev — collects today's commits across all branches and worktrees, writes a status note into each touched task log, updates the task's own row in progress.md when its status changed, adds the day's entry to the user's own status file (.ai/status/<name>.md) and new facts, refreshes PROJECT-STATUS.md, and prints a daily report to paste into the team chat, plus the exact push commands still needed. Use when the user says "end of day", "wrap up the day", "daily report", "today's summary" or "update my status before leaving".
argument-hint: "[--dry-run] [--date YYYY-MM-DD] [extra notes]"
---

# /{{PREFIX}}-report $ARGUMENTS

Close the working day so teammates and the manager see where each task stands without asking. You gather evidence, draft every update, let the user confirm once, then write the workspace files. You never push and never commit code.

Answer in the language the user writes in. Notes and reports follow the user's own wording when they add any.

## 0. Locate workspace and repo

- `AI=.ai` when `.ai/TEAM.md` exists. In a git worktree `.ai` is usually missing: resolve the main checkout with `git rev-parse --path-format=absolute --git-common-dir` (its parent directory) and use `<main>/.ai`.
- `AI=overlay/.ai` when the session is opened in `{{WS_NAME}}`; then `REPO=../{{CODE_REPO}}` if it exists, otherwise skip the git steps and say so.
- Neither → the workspace is not installed; point to `SETUP.md` and stop.
- `WS` = the workspace root (`realpath $AI/../..`). `T=$AI/tasks/{{TRACK}}`.
- Date: `--date` or today (local time). Arguments other than flags are extra notes from the user; include them.

## 1. Who

`git config user.name` → row in `$AI/TEAM.md` (column "Git username" lists every alias). Use all aliases of that person for `--author`. No match → ask the name; do not guess.

## 2. Collect evidence (read-only)

| What | How |
|---|---|
| Today's commits | `git -C $REPO log --all --since="<date> 00:00" --until="<date> 23:59" --author=<alias> …` for each alias, with hash, time, subject, branch (`%D` or `git branch -a --contains`). Include merge commits (PR merges) |
| Task of each commit | Branch `feature/<area>-<task-id>`, or `[TASK]` / `Task: TASK` in the message. Everything else → "outside tasks", grouped by branch |
| Hook log | Today's rows by this person in `$T/log/*.md` (cross-check; the hook counts a rename as 2 files) |
| Local state | `git -C $REPO worktree list`; per worktree: uncommitted file count. Branches ahead of their upstream, or with no upstream but commits not on `origin/{{BASE_BRANCH}}` → "not pushed" |
| PRs | `gh pr list --author @me --state all --search "updated:>=<date>"` (or `glab mr list`) only if the CLI is installed and authenticated; otherwise skip silently |
| Plan context | Task rows in `progress.md` §2, the current month in `plan.md` (order and dependencies) |
| Handoff notes | Unanswered notes `- [date] <A> → <user>: …` in task logs (skill `{{PREFIX}}-status` §1). List them in the draft; the user's note on that task today answers them |
| This session | What was done, tested or decided in the current conversation (mark it as "this session") |

Never read `.env*` or credential files. When showing diffs, list files first (`--stat`) and exclude secret files with a pathspec.

## 3. Draft (show once, then confirm)

Draft everything below in one message and ask the user to confirm or correct it. `--dry-run` → show the draft and stop.

1. **Task notes** — one line per task touched today, for `log/<TASK>.md`:
   `- [YYYY-MM-DD] <name>: <status> · done … · remaining … · blocked …`
   Base "done" on commits and session evidence only. Unknown → leave the slot out, do not invent.
2. **Status changes** for `progress.md` §2:
   - Commits exist and the row is ⬜ → propose 🟡 + name + branch/commit.
   - PR merged into `{{BASE_BRANCH}}` (commit reachable from `origin/{{BASE_BRANCH}}`) and the task scope is done → propose ✅ with the PR number / commit. Never ✅ without evidence; ask when unsure.
3. **Status entry** for `$AI/status/<name>.md` (§4 template below).
4. **Facts** — only non-obvious findings (took >10 min, trap, doc wrong), format of `$AI/memory/facts.md`. None → say "none".
5. **Daily report** (§5 template).
6. **Month end** — last 2 working days of the month, or the month's row in the "Month-end actuals" table of `plan.md` still has no actual MD for this person → propose this person's actual MD for the month (per task, from the month's ✅ / 🟡 tasks and their logs); write it only after the user gives or confirms the numbers. When one column is shared by several people, write the person's part in "Notes" (`An 2.25 (A-1 0.25, …)`) and set the column total only when everyone's part is there.
7. **Weekly report** — today is Friday (or the last working day of the week), or the previous ISO week has no `$AI/reports/weekly/<YYYY>-W<ww>.md` → draft that week's report with the rules of `/{{PREFIX}}-status report` (skill `{{PREFIX}}-status` §4) after the `PROJECT-STATUS.md` recompute.

## 4. Apply (after confirmation)

| File | Change |
|---|---|
| `log/<TASK>.md` | Insert the note at the top of `## Notes` (a status change goes into the note, e.g. `🟡 → ✅`). Missing file → create it with the hook layout (`# <TASK> — <task name>`, header line, `## Notes`, `## Commits` table). Never edit the header lines of an existing log: logs merge with `merge=union`, so an edited line from two machines ends up twice |
| `progress.md` | Only the §2 rows of tasks the user confirmed: status, "Owner · PR", evidence. Keep the evidence cell short (≤ ~250 characters: PR / commit + what is left); details go into the task note. Never touch the header, §1 or §6: counts are computed by `/{{PREFIX}}-status update`, daily history lives in `log/<TASK>.md`, §6 is only for plan changes and only when the user asks. Rows edited by different people merge automatically (row-level merge driver), the same row edited by two people still conflicts |
| `status/<name>.md` | `<name>` = the person's "Name" in `TEAM.md`, lowercase. New entry at the top (below the header block). One entry per day: if today's entry exists, update it. Keep 3 entries (the file is loaded into every session); move older ones to the top of `status/archive/<name>.md`. File missing → create it with the header below and add `@status/<name>.md` to `$AI/STATUS.md`. Never write another person's file or the body of `STATUS.md` |
| `memory/facts.md` | Confirmed facts under the matching section |
| `PROJECT-STATUS.md` + `PROJECT-STATUS-SUMMARY.md` | Recompute both with the rules of `/{{PREFIX}}-status update` (skill `{{PREFIX}}-status` §3) |
| `reports/weekly/<YYYY>-W<ww>.md` | Only when item 7 applies: write it with the layout of skill `{{PREFIX}}-status` §4 "Save" (after the recompute above) |

New status file header:

```
# Session status — <Name>

> Only <Name> (and the AI in <Name>'s sessions) writes this file, so it never conflicts with others.
> Newest entry at the **top**; keep 3 entries, move older ones to `archive/<name>.md`. Entry template: skill `{{PREFIX}}-report` §4.

---
```

Status entry template:

```
## YYYY-MM-DD — <name> (+ AI tool) — <short title>

**Done**
- <task / work> (commit, PR)

**In progress**
- <task>: remaining … (branch, "not pushed" if so)

**Next steps**
1. …

**Blockers / decisions needed**
- … (or "None")

**Files changed**
- <repo/branch: main file groups>

**Recorded in memory/facts.md?** Yes / No
```

Do not edit other sources (`plan.md` except the month-end actuals of §3 item 6, `TEAM.md`, ADRs). Contradictions you notice go into PROJECT-STATUS §7.

## 5. Daily report (print, do not send)

```
## Daily report YYYY-MM-DD — <name>
**{{TRACK}}:**
- <TASK> <short name>: <status> — <what was done> (<commit / PR>)
**Outside tasks:**
- <work> (<PR / branch>)
**In progress / not pushed:** <branch: n commits not pushed, n files not committed>
**Tomorrow:** <next task per plan + dependencies>
**Blocked / help needed:** <who needs to do what> (or "None")
```

No commit and no session evidence for a 🟡 task → write "no update" for it. Offer a draft in the client's language (marked "draft") only when asked.

## 6. Share — tell, do not run

End with the exact commands the user still has to run, nothing pushed by you:

- Each branch with unpushed commits: `git -C <worktree> push -u origin <branch>`.
- Workspace files are shared by the code repo's `pre-push` hook (`scripts/share.sh`). No code push today → `<WS>/scripts/share.sh`. Share early (start of day, right after a task changes status): the shorter two machines diverge, the fewer conflicts. Run it yourself only if the user asks in this session.
- Uncommitted code changes → list them and ask; never commit or stash them.
- Open PR still needed for a finished task branch → say which base (`{{BASE_BRANCH}}`) and who reviews (`plan.md` "Ground rules", hot-file owners in `TEAM.md`).

Final message: what was written (files), the daily report, and the commands to run.
