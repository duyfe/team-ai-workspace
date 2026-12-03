# 04 — Status & sync

## Who writes which file

| File (in `overlay/.ai/`) | Written by | When | Committed? |
|---|---|---|---|
| `tasks/{{TRACK}}/progress.md` | Task owner (only their §2 row; §1 holds no counts, §6 only plan changes) | Claiming, finishing, new decisions (§5) | Yes |
| `tasks/{{TRACK}}/progress-archive.md`, `log/archive/` | Only `flow.py archive` (maintainer, month end) — moves ✅ / ⛔ rows idle for 14+ days and their logs | Month end | Yes (union merge) |
| `tasks/{{TRACK}}/plan.md` | Lead / CTL | Start of month, plan changes, month end (actual MD) | Yes |
| `tasks/{{TRACK}}/log/<TASK>.md` → Commits | `post-commit` hook | Every commit with a task ID | Yes |
| `tasks/{{TRACK}}/log/<TASK>.md` → Notes | Dev or AI (`/{{PREFIX}}-status note`) | End of session, when blocked, on status change | Yes |
| `tasks/{{TRACK}}/runs/<name>/*.md` | Skills / long procedures | Each run | Yes (except `qa/`) |
| `status/<name>.md` | Only that person (or the AI in their session); `STATUS.md` only imports | End of session, `/{{PREFIX}}-report` | Yes |
| `memory/facts.md` | Dev or AI | A trap is found | Yes |
| `PROJECT-STATUS.md` + `PROJECT-STATUS-SUMMARY.md` | `/{{PREFIX}}-status update`, `/{{PREFIX}}-report` | When data is stale, end of day | **No** — generated per machine |
| `reports/weekly/<year>-W<week>.md` | `/{{PREFIX}}-status report`, `/{{PREFIX}}-report` on Fridays | Weekly, a rerun overwrites | Yes — the status readable without AI |

Why so many small files: each log / status file usually has one writer → almost no conflicts when several devs push. `memory/facts.md`, `log/*.md`, `status/archive/*.md` use `merge=union` (`.gitattributes`): when two people add lines, git keeps both. `progress.md` and `plan.md` do not use union (it would keep both the old and the new version of an edited row); they use a row-level merge (`merge=table-rows`): two people editing **different** rows — even adjacent ones — merge automatically; only different edits to **the same** row conflict. The driver `scripts/merge-table-rows.py` (needs `python3`) is registered in each machine's `.git/config` by `share.sh`.

## From commit to report

```mermaid
sequenceDiagram
  participant D as Dev
  participant R as {{CODE_REPO}}
  participant W as Workspace (dev machine)
  participant G as Workspace remote
  participant M as Manager
  D->>R: git commit (branch …-A-6)
  R->>W: post-commit hook → log/A-6.md += 1 row
  D->>W: /{{PREFIX}}-status note A-6 …
  D->>R: git push
  R->>W: pre-push hook → share.sh (background)
  W->>W: commit .ai/ "status: <name> …"
  W->>G: pull --rebase, push
  M->>G: /{{PREFIX}}-status (pulls first)
  M->>M: /{{PREFIX}}-status update → PROJECT-STATUS.md + summary
```

## Task ID

The hook looks, in order, for:

1. A trailer in the commit message: `Task: A-6`
2. A tag in the subject: `fix(api): handle timeout [A-6]`
3. The branch suffix: `feature/<area>-A-6`

IDs look like `A-6`, `W0-2`, `F-1a`, `BE-1` (letters/digits, dash, number, optional lowercase letter). None found → `log/_no-task.md`. Commits during rebase / cherry-pick are not logged (no duplicates); `--amend` logs one more row with the new hash.

## What share.sh does

0. With `python3` → registers the `table-rows` merge driver in `.git/config` (once per machine).
1. The workspace must be on branch `{{WS_BRANCH}}` (other branch → skipped with a reason).
2. `git add overlay/.ai` → commit `status: <name> <date> (<n> files)` (only `.ai/` data; agents / skills / scripts are committed by hand after review).
3. No remote → stops here ("committed locally").
4. `git pull --rebase --autostash`. Conflict → aborts the rebase, reports it; the code push is **not** affected.
5. `git push`, then `sync.sh` copies new agents / skills (from teammates) into the code repo.

## Resolving conflicts

| Situation | What to do |
|---|---|
| `share.sh` reports CONFLICT | Check the error line (it may be a network error). `cd {{WS_NAME}} && git pull --rebase` → fix the conflicted file (usually `progress.md` when 2 people edited **the same** row: merge the content, remove the `<<<<<<<`, `|||||||`, `=======`, `>>>>>>>` markers; `grep -rn '^<<<<<<<' overlay/.ai` must print nothing) → `git add` → `git rebase --continue` → `scripts/share.sh` |
| Conflict in `log/<TASK>.md`, `memory/facts.md` | Does not happen: `merge=union` keeps both sides. If two people edited a log's header line → union keeps both lines, delete the old one |
| `STATUS.md` | Does not happen: everyone writes their own `status/<name>.md` |
| `PROJECT-STATUS*.md` | Never committed, never conflicts |
| `reports/weekly/<year>-W<week>.md` | Rare: the AI pulls before writing. Two machines created the same week → keep the newer one, then `git rebase --continue` |

## Zip mode (no remote)

Hooks still log on your machine, `share.sh` only commits locally. Others see nothing until it is collected by hand. Several devs working in parallel need a remote.
