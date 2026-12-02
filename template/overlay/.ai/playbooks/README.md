# Shared playbooks

Playbook = a proven way of doing one kind of work. Prefer an existing **command / skill**; use a prompt only when there is no skill yet.

| Playbook | Use when | How to run | Owner | Rating |
|---|---|---|---|---|
| (skill) | Status questions, snapshot update, weekly report, task notes | `/{{PREFIX}}-status`, `update`, `report`, `note` | everyone | Proven |
| (skill) | End of day: task notes, status, daily report | `/{{PREFIX}}-report` | devs | Proven |
| `monthly-start.md` | Start of month: pick work, check branches, brief the AI | prompt in the file | everyone | |
| `code-review.md` | Review a PR before sending it to a reviewer | agent `code-reviewer` | Tech Lead | |
| `debug.md` | Find the cause of a bug | prompt | Dev | |
| `spec-to-tasks.md` | Split a client request into tasks | prompt | CTL / Lead | |
| `release-notes.md` | Write release notes from a list of PRs | prompt | CTL | |

## Shared agents (`.claude/agents/`)
| Agent | What it does | Writes code? |
|---|---|---|
| `code-reviewer` | Reviews a diff against `.ai/rules.md`, conventions, DoD | No |

## Contributing a new playbook / agent / skill
1. Copy an existing structure. 2. Try it ≥3 times, record the results. 3. Open a PR in `{{WS_NAME}}`, ask one person to try it. 4. Add it to the table above and to `INDEX.md`.
