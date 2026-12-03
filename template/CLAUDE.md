# CLAUDE.md — {{WS_NAME}} opened directly

> Used when Claude Code is opened in the `{{WS_NAME}}` folder (no code repo needed) — for managers / CTL, or when you only need to ask about status or update documents.
> Sessions opened in `{{CODE_REPO}}` use `overlay/CLAUDE.md` (linked into the repo), not this file.

This workspace keeps the {{PROJECT}} project's information and status for the AI to manage; every role asks the AI to know where things stand.

- Documents: `overlay/.ai/` (it is `.ai/` inside the code repo). Index: `overlay/.ai/INDEX.md`.
- Status: `/{{PREFIX}}-status`, `/{{PREFIX}}-status update`, `/{{PREFIX}}-status report`, or ask in plain words.
- Features: `/{{PREFIX}}-flow` (board, gates), stages `/{{PREFIX}}-req`, `-define`, `-plan`, `-ship`, `-learn` work here; build / test / review need the code repo. Process: `overlay/.ai/workflows/lifecycle.md`.
- There is no source code here: questions that need the code → say a session in `{{CODE_REPO}}` is needed.
- Recording information (facts, task notes, `status/<name>.md`): follow `TEAM.md` §4–§5 (loaded below; `.ai/…` paths are `overlay/.ai/…` here).
- Editing the workspace itself (scripts, skills, docs): follow `docs/05-maintenance.md`. Never write secrets; do not edit `overlay/.claude/` unless asked.

Only the summary is preloaded; detailed status questions → `/{{PREFIX}}-status` reads the full `overlay/.ai/PROJECT-STATUS.md`.

@overlay/.ai/TEAM.md
@overlay/.ai/PROJECT-STATUS-SUMMARY.md
