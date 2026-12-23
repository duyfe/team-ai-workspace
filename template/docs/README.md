# {{WS_NAME}} documentation

The workspace keeps the {{PROJECT}} project's information and status (`{{CODE_REPO}}`, track `{{TRACK}}`) for the AI to manage. To know where things stand, ask the AI (`/{{PREFIX}}-status`) or read `progress.md` / the weekly reports on the remote.

## What to read by role

| You are | Read in order | Time |
|---|---|---|
| Dev | [SETUP](../SETUP.md) → [01 Overview](01-overview.md) → [02 Dev guide](02-dev-guide.md) → [08 Feature lifecycle](08-feature-lifecycle.md) | ~40 min |
| Manager / CTL / PM | [03 Manager guide](03-manager-guide.md) → [08 Feature lifecycle](08-feature-lifecycle.md) | ~25 min |
| Workspace maintainer | Everything, especially [04 Status & sync](04-status-and-sync.md), [05 Maintenance](05-maintenance.md) | ~1 hour |

## Documents

| File | Content |
|---|---|
| [01-overview.md](01-overview.md) | Purpose, components, how the workspace attaches to the code repo, data flow |
| [02-dev-guide.md](02-dev-guide.md) | A dev's day: claim a task, branch, commit, notes, push, ask the AI |
| [03-manager-guide.md](03-manager-guide.md) | Asking for status, weekly reports, reading files on the remote |
| [04-status-and-sync.md](04-status-and-sync.md) | Who writes which file, how data flows from commit to report, resolving conflicts |
| [05-maintenance.md](05-maintenance.md) | Editing agents / skills / docs, releasing, maintenance schedule, uninstalling |
| [06-command-reference.md](06-command-reference.md) | Every command, script, skill, option |
| [07-troubleshooting.md](07-troubleshooting.md) | Common errors and fixes |
| [09-ai-tools.md](09-ai-tools.md) | Using the workspace with Codex, Cursor, Copilot… as well as Claude Code |
| [08-feature-lifecycle.md](08-feature-lifecycle.md) | The 8 stages (Requirement → Learn), gates and hard gates, who runs which skill, `flow.py` |

Documents for the AI (coding rules, plan, progress…) live in `overlay/.ai/` — index: `overlay/.ai/INDEX.md`.
