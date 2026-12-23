# AGENTS.md — {{WS_NAME}} opened directly

> For any AI tool opened in the `{{WS_NAME}}` folder (no code repo needed): managers / CTL, or when you only need to ask about status or update documents. Claude Code loads it through `CLAUDE.md`.
> Sessions opened in `{{CODE_REPO}}` use `overlay/AGENTS.md` (linked into the repo), not this file.

This workspace keeps the {{PROJECT}} project's information and status for the AI to manage; every role asks the AI to know where things stand.

- **Read `overlay/.ai/TEAM.md` first**, unless it is already in your context: team, ways of working, secrets.
- Documents: `overlay/.ai/` (it is `.ai/` inside the code repo). Index: `overlay/.ai/INDEX.md`.
- Skills: `.agents/skills/` and `.claude/skills/` (same content). When someone types `/{{PREFIX}}-<name>` or `${{PREFIX}}-<name>`, or asks for that work in plain words, use the skill; if your tool does not list it, open its `SKILL.md` and follow it.
- Status: `{{PREFIX}}-status`, with `update` or `report`, or ask in plain words.
- Features: `{{PREFIX}}-flow` (board, gates), stages `{{PREFIX}}-req`, `-define`, `-plan`, `-ship`, `-learn` work here; build / test / review need the code repo. Process: `overlay/.ai/workflows/lifecycle.md`. You never approve a gate yourself.
- There is no source code here: questions that need the code → say a session in `{{CODE_REPO}}` is needed.
- Recording information (facts, task notes, `status/<name>.md`): follow `TEAM.md` §4–§5 (`.ai/…` paths are `overlay/.ai/…` here).
- Editing the workspace itself (scripts, skills, docs): follow `docs/05-maintenance.md`. Never write secrets; do not edit `overlay/.claude/` unless asked.

Detailed status questions → `{{PREFIX}}-status` reads the full `overlay/.ai/PROJECT-STATUS.md`; the summary is not enough.
