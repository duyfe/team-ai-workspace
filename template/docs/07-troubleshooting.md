# 07 — Troubleshooting

Always start with:

```bash
<ws>/scripts/doctor.sh <repo>
```

## Installation

| Symptom | Cause | Fix |
|---|---|---|
| `FAIL .ai is a real file/dir, not linked` | Not installed or replaced | `install.sh <repo>` |
| `FAIL .ai links to …` (other path) | The workspace folder was moved | `install.sh <repo>` from the new location |
| `FAIL agents/skills out of sync` | The workspace has a newer version, or you edited them in the repo | `sync.sh <repo>`; if the repo edit was intended: `sync.sh collect <repo>` |
| `WARN hook … missing` | Installed with `--no-hooks`, or another tool overwrote the hook | `install.sh <repo>` (other hook content is kept) |
| `WARN … is not ignored in {{CODE_REPO}}` | The code repo does not ignore the installed paths | `printf '%s\n' .ai CLAUDE.md AGENTS.md .claude .agents >> <repo>/.git/info/exclude` |
| `WARN template placeholders still present` | `{{…}}` variables left after creating from the template | Tell the maintainer; fill in the right values |
| `WARN workspace is not a git repo / no remote` | Zip mode | Logs stay on your machine ([04](04-status-and-sync.md#zip-mode-no-remote)) |

## AI tools

| Symptom | Fix |
|---|---|
| The AI does not know `.ai/TEAM.md`, answers generically | Open a **new session**; approve the `CLAUDE.md` import prompt (the file lives outside the repo) |
| `/{{PREFIX}}-status` is missing | `sync.sh <repo>`, then open a new session. Not Claude Code: `.agents` must be ignored first — [09](09-ai-tools.md) |
| `/{{PREFIX}}-status` says "workspace not installed" | Wrong folder — open `{{CODE_REPO}}` (installed) or `{{WS_NAME}}` |
| `/{{PREFIX}}-status` says data is stale | `/{{PREFIX}}-status update`; with a remote, check that `share.sh` works |
| `flow: no members found in TEAM.md` | The scripts read the names from the heading `## 2. Members & roles`: keep those words when translating (`## 2. Members & roles (…)`), names in the first column |
| The AI does not recognise you | Add this machine's `git config user.name` to the "Git username" column in `TEAM.md` |

## Task logs & sharing

| Symptom | Fix |
|---|---|
| A commit is not in the task log | The branch has no task ID suffix and the message has no `[ID]` → see `log/_no-task.md`; rename the branch for the next commits |
| Logged into the wrong task | Wrong ID in the branch name; move the row to the right log file |
| Others do not see my log | Code not pushed and `share.sh` not run; or the workspace has no remote. See `<ws>/.share.log` |
| `share: CONFLICT …` | See [04 — Resolving conflicts](04-status-and-sync.md#resolving-conflicts) |
| `share: workspace is on branch … — skipped` | You are editing the workspace itself on a branch. Commit, merge it, `git switch {{WS_BRANCH}}`, run `share.sh` again |
| Commit warns `⚠ <TASK> has no owner` / `is assigned to <someone else>` / `is already ✅` | Put your name on the task row in `progress.md` §2, then `share.sh`; if the task belongs to someone else, ask before continuing |
| `share: push failed` | Network / VPN / workspace repo permissions. Run `share.sh` again later |

Still stuck: write it under "Blockers" in your `status/<name>.md` and message the workspace maintainer with the `doctor.sh` output.
