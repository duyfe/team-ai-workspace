# CLAUDE.md — aiw

> Opened in aiw: the one folder that manages a team's project workspaces, feature lifecycle and knowledge. Keep this file short (it loads every session).

**What lives here:** `bin/aiw` (CLI; Windows cmd / PowerShell: `bin\aiw` → `aiw.cmd`), `template/` (what every child workspace is made from), `hub/` (this machine's registry + status, gitignored), `workspaces/<slug>/` (child workspaces, each its own git repo and remote, gitignored here), `kb/` (knowledge: engine tracked here; data shared only in a team repo — `kb/knowledge-base/projects`, `graph`, `_imports`; index and MCP config never committed).

## Rules
1. **One project per workspace.** A project workspace holds only its own project's data and may be pushed to that client's / team's GitHub. Never copy another project's files, knowledge, names or numbers into it. Knowledge → project only through `aiw <project> export` (its own `projects/<kb_project>/` alone).
2. **Two kinds of checkout** (`bin/aiw doctor` says which): the **tool repo** (template, upstream) never holds data — KB data folders stay ignored; a **team repo** (`aiw init --name …`) shares its knowledge data (`aiw share`). In both, `hub/`, `workspaces/`, the KB index and MCP config are never committed, and tracked tool files must not name a project, repo, client org or personal path — `bin/aiw leaks` before every commit.
3. Template changes reach children only through `aiw sync` (customized files get `<file>.aiw-new`, never overwritten). Data files of a child (TEAM, AGENTS, context, tasks, features, memory, status) are never synced.
4. KB work (lookups and changes under `kb/`) follows `kb/AGENTS.md`: KB-first lookup, MCP `kb-graph`, frontmatter vocabulary, `bin/aiw build` must pass, no secret values, knowledge data is committed only in a team repo (`aiw share`, run by the user or on request); engine changes are committed by the user after `bin/aiw leaks` is clean. Knowledge tools: `bin/aiw refresh | build | viewer | test | mcp`.
5. Never commit / push a child or the KB unless asked; children share with their own `scripts/share.sh`.

## Commands
| Need | Run |
|---|---|
| Set up: make this clone the team repo / a teammate's machine | `bin/aiw init --name <team> --remote <url>` · `bin/aiw init` — `/aiw-add` |
| Add a project (new / from its remote / existing folder) | `bin/aiw add --name <p> [--remote <url>] [--path <dir>]` — `/aiw-add` |
| Every project · one project · save the week's team report | `bin/aiw status` · `bin/aiw <p> status` · `bin/aiw status --save` — `/aiw-status` |
| Team: members, projects | `TEAM.md`, `projects.json` (team repo) · get every team project: `bin/aiw add --all` |
| A project's feature lifecycle | `bin/aiw <p> flow board` · `bin/aiw <p> flow next F012` |
| Template / tool updates | `bin/aiw <p> sync --dry-run` · `bin/aiw upgrade` — `/aiw-sync` |
| Knowledge: refresh, build, viewer, export to a project, collect lessons, share with the team | `bin/aiw refresh` · `build` · `viewer` · `aiw <p> export` · `aiw <p> candidates` · `aiw share` — `/aiw-knowledge` |
| Link a project into its code repo | `bin/aiw <p> install <repo>` |
| Old workspace → knowledge layer (`.ai/knowledge/`) | `bin/aiw <p> sync` → `bin/aiw <p> migrate knowledge [--dry-run]` |
| Health check · leak scan before a commit | `bin/aiw doctor` · `bin/aiw leaks` |

Install / set up (any of the above for a person): follow `docs/install-ai.md` · people: `docs/install.md` · structure: `README.md` · process inside a project workspace: `template/overlay/.ai/workflows/lifecycle.md`.
