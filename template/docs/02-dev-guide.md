# 02 — Dev guide

> Prerequisite: installed per [SETUP](../SETUP.md), `doctor.sh` reports `0 fail`.
> Every `/...` command is typed in your AI tool opened in `{{CODE_REPO}}`. Some tools use `$` instead of `/`, or plain words: [09](09-ai-tools.md).

## A working day

```mermaid
flowchart TD
  A["Start of day: /{{PREFIX}}-status — my work"] --> B["Claim the task in progress.md, create a branch"]
  B --> C["Work with the AI"]
  C --> D["Commit (with task ID) → hook logs it"]
  D --> C
  C --> E["End of session: /{{PREFIX}}-status note · end of day: /{{PREFIX}}-report"]
  E --> F["git push → workspace is shared automatically"]
```

### 1. Start of day — know your work

```
/{{PREFIX}}-status
```
or ask in plain words: "what tasks do I have left this month?", "what is A-7 waiting for?".

The AI recognises you from `git config user.name` + `TEAM.md` and answers: this month's tasks in order, what blocks you (dependencies, hot files, reviews), reminders others left for you. With a remote, it pulls the latest workspace first.

### 2. Claim a task and create a branch

1. Find the task in `.ai/tasks/{{TRACK}}/plan.md` (monthly table) and `progress.md`.
2. Change your task in `progress.md` from ⬜ to 🟡 and put your name in the owner column (only your row), then `../{{WS_NAME}}/scripts/share.sh .` so others see it.
3. Create the branch from `{{BASE_BRANCH}}`:

```bash
git switch {{BASE_BRANCH}} && git pull --ff-only
```
```bash
git switch -c feature/<area>-A-6
```

The branch name **ends with the task ID** (`…-A-6`, `…-W0-2`, `…-F-1a`) → every commit on it lands in the right task log.

### 3. Work

| Kind of work | How |
|---|---|
| Regular coding | Hand it to the AI; it follows `.ai/rules.md` and `AGENTS.md` |
| Review before opening a PR | Playbook `.ai/playbooks/code-review.md` (agent `code-reviewer`) |
| Finding a bug | Playbook `.ai/playbooks/debug.md` (cause first, then the fix) |
| Work you repeat often | Propose it as a skill / playbook ([05 Maintenance](05-maintenance.md)) |

Coding rules: `.ai/rules.md`. Branches, commits, PRs: `.ai/context/02-team/coding-conventions.md`.

### 4. Commit

```bash
git commit -m "feat(auth): add password reset form"
```

- The `post-commit` hook appends a row to `.ai/tasks/{{TRACK}}/log/A-6.md`: time, who, hash, subject, file count, branch.
- Committing on a branch without a task ID → add `[A-6]` at the end of the subject, or a `Task: A-6` trailer. Without an ID the hook warns and logs into `log/_no-task.md`.
- The hook warns (never blocks) when the task has no owner, belongs to someone else, or is already ✅.

### 5. Status notes (end of session, when blocked)

```
/{{PREFIX}}-status note A-6 form done · email template remaining · blocked: waiting for the API from BE
```

The AI adds a dated line with your name at the top of "Notes" in `log/A-6.md`. This is what managers and teammates read to know what is left and what is blocked — commits alone are not enough. A reminder for someone else: `/{{PREFIX}}-status note A-6 → Binh: need the /reset endpoint`.

At the end of the day run `/{{PREFIX}}-report`: the AI collects today's commits across every branch / worktree, drafts a note per task, proposes `progress.md` status changes (you approve), adds an entry to `status/<name>.md`, refreshes `PROJECT-STATUS.md` + summary, and prints a daily report for the team chat plus the push commands still needed. The AI never pushes.

### 6. Push

```bash
git push -u origin feature/<area>-A-6
```

The `pre-push` hook runs `share.sh` in the background (no delay, never blocks the push): commit `.ai/` changes in the workspace → pull --rebase → push the workspace → sync new agents/skills. Output goes to `{{WS_NAME}}/.share.log`.

To share without pushing code (e.g. you only edited notes):

```bash
../{{WS_NAME}}/scripts/share.sh .
```

## Asking about others' work

| Question | The AI reads |
|---|---|
| "How far is A-7?" | `progress.md` + `log/A-7.md` + reports in `runs/` |
| "What is Binh working on?" | Monthly plan + logs with Binh's commits in the last 7 days + `status/binh.md` |
| "Is A-2 merged, can I start A-3?" | Status of A-2 + dependency order in `plan.md` |

## Don'ts

- Do not edit someone else's hot files — list "Hot-file entries" in the PR.
- Do not read / print `.env*` or credentials.
- Do not edit other people's task rows in `progress.md` or their `status/<name>.md`.
