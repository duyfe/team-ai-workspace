# SETUP — Installing the AI workspace for a new member

> Time: ~15 minutes. When done, post the output of `doctor.sh` in the team channel.
> After setup, read on: [docs/](docs/README.md) — guides by role.

## Who installs what

| Role | Install | Notes |
|---|---|---|
| Dev (FE / BE) | Steps 1–5 | |
| Manager / CTL / PM | Clone only (step 1), no code repo needed | Open the `{{WS_NAME}}` folder in your AI tool (Claude desktop app: Code tab) and ask `/{{PREFIX}}-status` or in plain words; `/{{PREFIX}}-status report` for a weekly report |

## Prerequisites
- Read/write access to the workspace repo `{{WS_REMOTE}}`.
- Devs: read access to `{{CODE_REPO}}`.
- `git`, `bash`, Python 3.8+ (feature lifecycle `flow.py`, row-level merge for `progress.md`), an AI coding tool: Claude Code (CLI or desktop app), or another one ([docs/09](docs/09-ai-tools.md)).
- **Windows:** install [Git for Windows](https://git-scm.com/download/win) (its Git Bash runs the scripts below — run them in Git Bash, or let `aiw` run them) and Python from python.org (tick *Add python.exe to PATH*). Turn on *Settings → For developers → Developer Mode* so `install.sh` can make real symlinks; without it, it makes a junction for `.ai/` and hard links for `CLAUDE.md` / `AGENTS.md` (rerun `install.sh` if an editor replaces one of them — `scripts/doctor.sh` tells you). The skills call Python as `python3` on macOS / Linux and `py -3` on Windows.

## 1. Clone the workspace next to `{{CODE_REPO}}`

```bash
cd ~/projects/<project>          # folder that holds {{CODE_REPO}}
git clone {{WS_REMOTE}} {{WS_NAME}}
```

Another location works too, as long as you pass the right path in step 2. Do not move the workspace after installing (links use absolute paths); if you did, run step 2 again.

`PROJECT-STATUS.md` and its summary `PROJECT-STATUS-SUMMARY.md` (preloaded in every session) are not in git (each machine generates its own). After cloning, run `/{{PREFIX}}-status update` once to get the first version.

## 2. Install into `{{CODE_REPO}}`

The installed paths (`.ai`, `CLAUDE.md`, `AGENTS.md`, `.claude`, `.agents`) must be ignored in the code repo. If they are not, and you may not change the repo's `.gitignore`, ignore them locally:

```bash
cd ~/projects/<project>/{{CODE_REPO}} && printf '%s\n' .ai CLAUDE.md AGENTS.md .claude .agents >> .git/info/exclude
```

Then install:

```bash
../{{WS_NAME}}/install.sh . --dry-run     # preview what changes
```
```bash
../{{WS_NAME}}/install.sh .
```

- Links `.ai/`, `CLAUDE.md`, `AGENTS.md` → workspace; copies agents + skills into `.claude/`, and skills into `.agents/skills/` for other AI tools.
- Installs 2 git hooks (inserted, existing hooks such as husky keep working): `post-commit` logs commits into the task log, `pre-push` shares the workspace when code is pushed. Skip with `--no-hooks`.
- Existing files (if any) move to `{{WS_NAME}}/backups/<timestamp>/`, never deleted.
- Left alone: `CLAUDE.local.md`, `.claude/settings.local.json`, `.claude/worktrees/`, an existing `.claude/launch.json`.
- Separate worktrees: run `install.sh <worktree-path>` for each.

## 3. Add yourself to `TEAM.md`

Open `overlay/.ai/TEAM.md` §2 and check that your row lists every alias in the "Git username" column (the value of `git config user.name` on **every** machine you use). Add what is missing, then run `scripts/share.sh`.

## 4. Personal settings (optional)

Put anything that only applies to your machine in `{{CODE_REPO}}/CLAUDE.local.md` (not shared), e.g. how you want the AI to answer, your own KB or tools.

## 5. Check

```bash
../{{WS_NAME}}/scripts/doctor.sh .
```

You need `result: 0 fail`. The `knowledge:` line runs `.ai/scripts/know.py check`: `OK`, or `WARN` with a reason (e.g. empty `repo_url` in `.ai/knowledge/_meta.yaml`). A `FAIL` there → `python3 overlay/.ai/scripts/know.py check` lists the lines to fix. `no .ai/knowledge/_meta.yaml yet` → the workspace predates the knowledge layer: whoever maintains it runs `aiw <project> sync`, then `aiw <project> migrate knowledge`.

Then open your AI tool in `{{CODE_REPO}}` (not Claude Code → also [docs/09](docs/09-ai-tools.md)):
- Claude Code: the first time it asks to approve the `CLAUDE.md` import (the file lives outside the repo) → approve.
- Try: "Read .ai/TEAM.md and tell me who I am in the team" — the answer must come from the file.
- Try: "How is {{CODE_REPO}} deployed?" — the answer should cite `.ai/index/knowledge.md` and a file in `.ai/knowledge/` with its verification status.
- Type `/` → `/{{PREFIX}}-status`, `/{{PREFIX}}-report` are listed.

## After setup

- Daily work (tasks, branches, commits, notes, `/{{PREFIX}}-report`, push): [docs/02](docs/02-dev-guide.md). Every command: [docs/06](docs/06-command-reference.md).
- Code is committed to `{{CODE_REPO}}` as usual; documents, task logs and reports live in the workspace (separate git repo) and are shared automatically on code push — mechanism, conflicts: [docs/04](docs/04-status-and-sync.md).
- Errors during setup or use: run `doctor.sh`, then see [docs/07](docs/07-troubleshooting.md).
