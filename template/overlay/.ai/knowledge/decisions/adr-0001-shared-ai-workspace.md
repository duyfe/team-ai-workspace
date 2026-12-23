---
title: ADR-0001 — Shared AI context in a separate workspace repo, installed into the code repo
date: {{TODAY}}
status: accepted
type: process
summary: The team's AI context lives in its own repo ({{WS_NAME}}); install.sh links .ai/, CLAUDE.md, AGENTS.md into {{CODE_REPO}} and copies agents / skills, so nothing internal is committed to the code repo.
affects: []   # process decision about the workspace, no code component
tags: [adr, ai, git, install, symlink]
---
**TL;DR:** The team's AI context (`.ai/`, `CLAUDE.md`, `AGENTS.md`, agents, skills) lives in a separate repo, `{{WS_NAME}}`. `install.sh` links `.ai/`, `CLAUDE.md`, `AGENTS.md` into `{{CODE_REPO}}` (edits land in the workspace) and copies agents/skills (loading symlinked agents/skills folders is not documented by Claude Code). The workspace does not depend on personal KBs / notes.

# ADR-0001: Shared AI context in a separate workspace repo

- **Date:** {{TODAY}} · **Status:** Accepted · **Decided by:** <Tech Lead>

## Context
- Everyone chats with the AI alone and re-explains the context; managers ask each person for status.
- The code repo often belongs to the client: we do not want to (or may not) commit internal documents, `.claude/` or `CLAUDE.md` there.

## Options
| Option | Pros | Cons |
|---|---|---|
| A. Commit into the code repo | One repo, visible to CI | Internal documents mixed into the client repo; may require changing the client's `.gitignore` |
| **B. Separate repo + `install.sh`** | Client repo untouched; own versioning; managers can use it without the code repo | Everyone installs it, agents/skills need `sync` |
| C. Share via Drive / zip | Simple | No history, copies drift |

## Decision
Option **B**.
- Linked (symlink): `.ai/`, `CLAUDE.md`, `AGENTS.md`. A symlinked CLAUDE.md and `@import` are supported (links outside the working folder need a one-time approval).
- Copied: agents in `.claude/agents/` and skills in `.claude/skills/`; skills also in `.agents/skills/`, which other AI tools read. `scripts/sync.sh` re-copies after a pull, reports drift, and has `collect` to bring local edits back to the workspace.
- The installed paths must be ignored in the code repo (`.gitignore` or `.git/info/exclude`).
- No links to personal KBs / notes; whoever has one adds it in their own `CLAUDE.local.md`.

## Consequences
- Agents/skills are edited in the workspace (or `sync.sh collect` after editing in the repo), then the workspace is committed.
- When Claude Code documents symlinked folders, agents/skills can switch to links (new ADR).
