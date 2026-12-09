---
name: aiw-add
description: Set up aiw — make a fresh clone of the aiw template the team's repo (aiw init), set up a teammate's machine, or add a project workspace (aiw add — new, cloned from its remote, or an existing folder) and link it to the code repo. Use for "set up aiw", "add project X", "join project X", "new project workspace".
argument-hint: '[project]'
---

# /aiw-add $ARGUMENTS

Follow `docs/install-ai.md` (rules, steps A–E, final report). Ask only what is missing, run from the aiw folder, show the output.

| Situation | Command |
|---|---|
| Fresh clone of the aiw template, team not set up yet | `bin/aiw init --name "<team>" --remote <team repo url>` (makes this folder the team repo; the user commits and pushes) |
| Teammate's machine (clone of the team repo) | `bin/aiw init` (machine set-up: knowledge folders, MCP config, venv command), then `bin/aiw add --all` (every project in `projects.json`) |
| Add a project (new, or join one that already has its workspace on GitHub) | `bin/aiw add --name <project> [--remote <project workspace repo url>]` — an empty remote → created from the template; a remote with a workspace → cloned |
| A workspace made before the knowledge layer (doctor: `no .ai/knowledge/_meta.yaml`) | `bin/aiw <project> sync`, the user commits, then `bin/aiw <project> migrate knowledge --dry-run` → run → fill `summary: TODO`, ADR `type` / `affects` with the user |
| A workspace already on disk | `bin/aiw add --name <project> --path <folder> --project … --code-repo … --prefix … --track …` (writes only `.aiw/`) |

Rules:
- `--name` is how the user calls it later (`aiw <name> status`); lowercase, digits, dash. Optional: `--project "Full name"`, `--code-repo <folder>`, `--prefix` (slash commands in the code repo, default `pj`), `--kb-project` (defaults to the name when the knowledge base has that project).
- After a new project: fill `overlay/.ai/TEAM.md`, `overlay/AGENTS.md`, `overlay/.ai/knowledge/` (`_meta.yaml`, `<code-repo>/*.md`; `know.py check` must pass; never mark `verified`); the user commits and pushes the project workspace; then `bin/aiw <name> install <path-to-code-repo>`. Optional: `bin/aiw <name> export` (that project's knowledge only).
- In a team repo every `aiw add` is recorded in `projects.json` (name → remote, KB project; no paths). A project created without a remote: `bin/aiw <name> remote <url>` later, so teammates can get it. Then the user shares team data with `bin/aiw share`.
- After `aiw init` on a new team: fill the team `TEAM.md` (members, roles, projects).
- Never commit or push for the user.
