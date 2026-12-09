---
name: aiw-knowledge
description: Knowledge base work in aiw — refresh and build the knowledge graph, give one project its knowledge (aiw <project> export), collect a project's ADRs, retro lessons and facts into the knowledge base under its rules, and share knowledge with the team (aiw share). Use for "update the knowledge base", "what do we know about X", "export knowledge to project X", "share the KB".
argument-hint: '[export | candidates] <project>'
---

# /aiw-knowledge $ARGUMENTS

Knowledge lives in `kb/knowledge-base/` (rules: `kb/AGENTS.md` — knowledge-first lookup, MCP `kb-graph`, vocabulary, no secret values). Tools: `bin/aiw refresh` (graph + index, only what is stale) · `bin/aiw build` · `bin/aiw viewer` · `bin/aiw test`.

## Knowledge → project
`bin/aiw <project> export --dry-run`, show the list, then run it: copies **only** `projects/<kb_project>/` into the project workspace (`overlay/.ai/context/kb/`), refuses secret-looking content. The user commits and shares the project workspace.

## Project → knowledge
1. `bin/aiw <project> candidates [--since YYYY-MM-DD]` lists ADRs, retro knowledge updates, facts, project-context changes.
2. With the user keep only system knowledge (architecture, stack, env, conventions, decisions) — never effort, schedule, assignments, progress.
3. Write into `kb/knowledge-base/projects/<kb_project>/` with the templates in `kb/knowledge-base/shared/templates/` (vocabulary values only, secret names / locations only), `verification.status: unverified` unless checked against code.
4. `bin/aiw build` must pass, then `bin/aiw refresh`.
5. Team repo: offer `bin/aiw share` (commits and pushes team data only: knowledge, `projects.json`, `TEAM.md`, `reports/`) — run it only when the user asks. Template repo: knowledge data is never committed.
6. Never write one project's data into another project's workspace.
