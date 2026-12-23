# Shared playbooks

Playbook = a proven way of doing one kind of work. Prefer an existing **command / skill**; use a prompt only when there is no skill yet.

| Playbook | Use when | How to run | Owner | Rating |
|---|---|---|---|---|
| (skill) | Status questions, snapshot update, weekly report, task notes | `/{{PREFIX}}-status`, `update`, `report`, `note` | everyone | Proven |
| (skill) | End of day: task notes, status, daily report | `/{{PREFIX}}-report` | devs | Proven |
| `monthly-start.md` | Start of month: pick work, check branches, brief the AI | prompt in the file | everyone | |
| `code-review.md` | Review a PR before sending it to a reviewer | agent `code-reviewer` | Tech Lead | |
| `debug.md` | Find the cause of a bug | prompt | Dev | |
| (skills) | Feature lifecycle: request → spec → plan → build → test → review → ship → retro, with gates (`workflows/lifecycle.md`) | `/{{PREFIX}}-flow`, `/{{PREFIX}}-req`, `-define`, `-plan`, `-build`, `-test`, `-review`, `-ship`, `-learn` | everyone | New |
| `release-notes.md` | Write release notes from a list of PRs | prompt | CTL | |

## Shared agents (`.claude/agents/`)
Claude Code starts them by name. Other tools: start a sub-agent or a new session with the file as its instructions.

| Agent | What it does | Writes code? |
|---|---|---|
| `code-reviewer` | Reviews a diff against `.ai/rules.md`, conventions, DoD, the feature's SPEC / CONTRACT | No |
| `evidence-checker` | Checks each AC, or whether a must-fix finding is real, against the code; has not seen it being written — stage 05 | No |
| `security-reviewer` | Security review of a diff (secrets, injection, access, data, dependencies, CI) — stage 05 | No |

## Contributing a new playbook / agent / skill
1. Copy an existing structure. 2. Try it ≥3 times, record the results. 3. Open a PR in `{{WS_NAME}}`, ask one person to try it. 4. Add it to the table above and to `INDEX.md`.
