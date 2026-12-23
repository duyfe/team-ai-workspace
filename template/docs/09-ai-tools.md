# 09 — Using the workspace with any AI tool

The process, documents and scripts are plain Markdown and Python: nothing in them needs one particular AI tool. Three things connect a tool to them.

| What | File in `{{CODE_REPO}}` | Who reads it |
|---|---|---|
| Instructions | `AGENTS.md` | Tools that support `AGENTS.md`. Claude Code reads it through `CLAUDE.md` |
| Skills (`{{PREFIX}}-flow`, `{{PREFIX}}-build`…) | `.agents/skills/`, `.claude/skills/` — same content | `.agents/skills/` is the shared location of the [Agent Skills](https://agentskills.io/specification) format; `.claude/skills/` is Claude Code's |
| Agents (`code-reviewer`…) | `.claude/agents/<name>.md` | Claude Code starts them by name; with other tools the review skill says how to run the same file in a sub-agent or a new session |

You edit one copy only, `overlay/.claude/` in the workspace; `scripts/sync.sh` fills the others.

## Per tool

From each tool's documentation, December 2026. Tools change quickly: the check below is what counts.

| Tool | Instructions | Skills | Type | Notes |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/` | `/{{PREFIX}}-flow` | Approve the `CLAUDE.md` import the first time |
| Codex | `AGENTS.md` | [`.agents/skills/`](https://learn.chatgpt.com/docs/build-skills) | `${{PREFIX}}-flow` or `/skills` | |
| Cursor | `AGENTS.md` (not confirmed) | [`.agents/skills/`, also `.claude/skills/`](https://cursor.com/docs/skills) | `/{{PREFIX}}-flow` (not confirmed) | A skill may be listed twice; both copies are the same |
| GitHub Copilot | `AGENTS.md` | [`.agents/skills/`, also `.claude/skills/`](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) | `/{{PREFIX}}-flow` | May be listed twice. VS Code documents fewer folders than GitHub: check. Agents that run on GitHub's servers cannot see these files, they are not in the code repo |
| Antigravity | not confirmed | [`.agents/skills/`](https://antigravity.google/docs/skills) | ask in words | Replaces Gemini CLI. Start with "Read AGENTS.md" if it did not |
| Any other | "Read `AGENTS.md` and follow it" | "Open `.agents/skills/{{PREFIX}}-flow/SKILL.md` and follow it" | ask in words | Needs to read files and run commands |

## Set up

1. The code repo must ignore `.agents` as well. `sync.sh` leaves `.agents/` out otherwise, so it never appears in the code repo's `git status`:

   ```bash
   cd <repo> && echo .agents >> "$(git rev-parse --git-common-dir)/info/exclude"
   ```
2. `<ws>/scripts/sync.sh <repo>`, then open a new session.
3. Workspace created before this page existed: its `overlay/AGENTS.md` belongs to the project, so updates do not touch it. Copy the **Skills** paragraph from the template's `overlay/AGENTS.md`.

## Check

Ask, in the code repo:

1. "Read .ai/TEAM.md: who am I in the team?" → your name and role.
2. "Which `{{PREFIX}}-` skills do you have?" → 11 names. None → it can still open them by path (last row above).
3. "Show the feature board" → it runs `python3 .ai/scripts/flow.py board` and shows the result.

## What stays the same, what differs

- **Same in every tool:** the 8 stages, the documents, and the gates. `flow.py` does the checking, so a tool that skips an instruction still cannot pass a gate with missing evidence.
- **Independent review:** a tool that cannot start sub-agents needs a new session for `evidence-checker` and `code-reviewer`. If one session does everything, the report must say "not independent".
- **Personal notes:** `CLAUDE.local.md` is read by Claude Code only. Use your own tool's personal settings.
- **Knowledge graph (`kb-graph`):** `aiw mcp` prints the command for Claude Code and the values any MCP client needs.
- **Data policy:** before using a new tool, check that `overlay/.ai/context/01-org/security-policy.md` allows it.
