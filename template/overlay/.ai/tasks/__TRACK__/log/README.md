# log/ — task timelines

One file per task, `<TASK>.md` (e.g. `A-6.md`, `F-1a.md`). Each file usually has one writer (the task owner), so conflicts are rare; files merge as union on pull.

| Part | Written by | When |
|---|---|---|
| Header (task name, owner) | `post-commit` hook, first commit | Automatic |
| `## Notes` | Dev or AI (`/{{PREFIX}}-status note <TASK> …`), **newest first** | End of a task session, when blocked, on status change |
| `## Commits` | `post-commit` hook (appends a row) | Every commit in `{{CODE_REPO}}` with a task ID |

Note format: `- [YYYY-MM-DD] An: 🟡 · done: login screen · remaining: password reset · blocked: waiting for the API from BE`
Reminder for someone else: `- [YYYY-MM-DD] An → Binh: <text>` (shown at the top of Binh's `/{{PREFIX}}-status` answers until Binh writes a note on the task).

The official status (⬜ 🟡 ✅) stays in `progress.md`; the log is the detailed timeline. `_no-task.md` collects commits without a task ID.
Do not edit the header lines of an existing log (union merge would keep both versions). Logs reach others on code push (`pre-push` hook → `scripts/share.sh`) or when `scripts/share.sh` is run.
