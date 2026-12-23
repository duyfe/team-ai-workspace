# Installing aiw — guide for people

> For: team lead (first-time setup), every teammate (new machine), whoever adds a project.
> Time: team setup ~20 min · a teammate's machine ~10 min · one project ~15 min.
> Letting an AI agent do it: hand it [install-ai.md](install-ai.md). It follows the same steps and stops where a person must decide.

New to aiw: read [guide.html](guide.html) first (Vietnamese, open it in a browser). Structure, layers and what is committed where: [README § Structure](../README.md#structure).

## 0. Which path are you on?

| You are | Do | Sections |
|---|---|---|
| Team lead, the team has no aiw yet | Make the team repo once | 1 → 2 → 4 → 5 → 6 |
| Teammate, the team repo exists | Set up your machine, get the projects | 1 → 3 → 6 |
| Anyone, adding a project | Add it, fill it, link it to the code | 4 → 5 → 6 |
| Your workspace was made before the knowledge layer | Upgrade it | 7 |
| Manager / PM (no code) | Clone the team repo + the project workspaces, open them in your AI tool | 1 → 3, then [template/docs/03](../template/docs/03-manager-guide.md) |

Names used below: `<team>` = team name (e.g. `acme`), `<p>` = project name (`shop`, lowercase, digits, dash), `<repo>` = the code repo folder.

## 1. Prerequisites

| Tool | macOS / Linux | Windows | Check |
|---|---|---|---|
| git | Xcode CLT / package manager | [Git for Windows](https://git-scm.com/download/win) — its Git Bash runs the workspace scripts | `git --version` |
| Python 3.8+ | system or python.org | python.org, tick *Add python.exe to PATH* | `python3 --version` (Windows: `py -3 --version`) |
| bash | built in | from Git for Windows (aiw finds it; never WSL's) | `bash --version` |
| An AI coding tool | Claude Code (CLI or desktop app), or [another one](../template/docs/09-ai-tools.md) | same | e.g. `claude --version` |
| Access | read/write on the team repo and each project workspace repo; read on the code repo | same | `git ls-remote <url>` |

Windows: turn on *Settings → System → For developers → Developer Mode*, so `install.sh` makes real symlinks. Without it you get a junction for `.ai/` and hard links for `CLAUDE.md` / `AGENTS.md`; rerun the install if an editor replaces one of them. `doctor.sh` tells you when that has happened.

Optional, only for the team knowledge graph and MCP (`kb/`): a Python venv. `aiw init` prints the exact command. Without it everything else works.

## 2. Team lead: make the team repo (once per team)

1. Create an **empty** private repo for the team on GitHub (or another host), e.g. `<team>-aiw`. Leave out the README and license.
2. Clone the aiw template and turn it into the team repo:

```bash
git clone <aiw template url> ~/projects/<team>-aiw
```
```bash
cd ~/projects/<team>-aiw && bin/aiw init --name "<team>" --remote <team repo url>
```

   This folder becomes the team repo: `origin` = team, `upstream` = template. It writes `aiw.team.json`, `TEAM.md`, `projects.json`, the knowledge folders and the MCP config, then prints two commands for you to run yourself: the venv and `claude mcp add`.

3. Fill `TEAM.md`: members, roles, and who works on which project.
4. Review, then commit and push yourself:

```bash
bin/aiw leaks && bin/aiw doctor
```
```bash
git add -A && git commit -m "team: init" && git push -u origin main
```

`bin/aiw doctor` must print `team instance '<team>'`. `hub/`, `workspaces/`, the KB index and the MCP config are ignored. Never force-add them.

5. Optional: `bin/aiw cli` puts `aiw` on your PATH (macOS / Linux: a link in `~/.local/bin`; Windows: prints a PowerShell command to run). The rest of this guide writes `aiw`; without the link, use `bin/aiw` from the team folder.

## 3. Teammate: set up your machine

```bash
git clone <team repo url> ~/projects/<team>-aiw && cd ~/projects/<team>-aiw
```
```bash
bin/aiw init && bin/aiw add --all && bin/aiw cli
```

- `aiw init` (no `--name`) only prepares this machine. It never changes the team's data.
- `aiw add --all` clones every project listed in `projects.json` into `workspaces/<p>/`. A project without a recorded remote is skipped, with the name of who can fix it.
- Then for each project you code on: section 6.

Check: `aiw status` lists every project, its template version and the **Knowledge** column.

## 4. Add a project

| Situation | Command |
|---|---|
| New project, nothing exists yet | `aiw add --name <p> --project "Full name" --code-repo <repo> [--track phase1] [--base-branch develop]` |
| New project with an empty remote ready | the same, plus `--remote <workspace repo url>` → created from the template, remote set |
| The project workspace already exists on GitHub | `aiw add --name <p> --remote <workspace repo url>` → cloned |
| A workspace already on disk (made before aiw) | `aiw add --name <p> --path <folder> --project … --code-repo … --prefix … --track …` → writes only `.aiw/` |

Options: `--prefix` (slash commands `/<prefix>-status`; keep the default `pj` so every project shares the same commands), `--track` (task folder, default `main`), `--base-branch` (default `main`), `--kb-project` (team KB project; defaults to `<p>` when the KB has it).

In a team repo every `add` is recorded in `projects.json` (name → remote, KB project; never a path). For a project created without a remote, run `aiw <p> remote <url>` later, then `aiw share`, so teammates can get it.

## 5. Fill the new workspace (whoever adds the project)

Open the workspace (`aiw <p> path`) and fill it before inviting the team. Every file marks its gaps with `<…>` or `TODO`.

| # | File | What |
|---|---|---|
| 1 | `overlay/.ai/TEAM.md` | project, members. The **Git username** column must list every `git config user.name` each person uses, on every machine |
| 2 | `overlay/AGENTS.md` | repo overview, 5–10 mandatory rules, dev commands |
| 3 | `overlay/.ai/rules.md`, `context/02-team/*`, `context/03-project/project-brief.md` | coding rules, conventions, definition of done, brief |
| 4 | `overlay/.ai/knowledge/_meta.yaml` | each component (`<repo>` to start with): `repo_url`, `primary_devs` |
| 5 | `overlay/.ai/knowledge/domain.md`, `<repo>/architecture.md`, `codebase-map.md`, `tech-stack.md` | what is true about the system. Every file needs a 1–2 sentence `summary:`, because the index shows it in place of the file |
| 6 | `overlay/.ai/tasks/<track>/progress.md`, `plan.md` | task table (keep the column order, the hook reads it), monthly plan |
| 7 | `overlay/.ai/context/01-org/security-policy.md` | allowed AI tools, the repo's secret files (names only) |

Tip: open your AI tool in the workspace and ask it to read the code repo and draft rows 2 and 5. Then review the drafts yourself.

Knowledge commands (run from the workspace; Windows: `py -3` for `python3`):

```bash
python3 overlay/.ai/scripts/know.py check            # must end with "0 error(s)"
```
```bash
python3 overlay/.ai/scripts/know.py new doc <repo> env-vars --title "Environment variables"
```
```bash
python3 overlay/.ai/scripts/know.py new adr "Use Cloud Run for the API" --component <repo>
```
```bash
python3 overlay/.ai/scripts/know.py verify overlay/.ai/knowledge/<repo>/architecture.md --by "<your name>" --status verified
```

Only a person marks knowledge `verified`, after checking it against the code or the console. `--by` must be a name in `TEAM.md` §2. A new file from `know.py new` keeps `summary: TODO`, and `check` counts it as an error until you fill it. An AI agent runs `verify` only when that person tells it to. Full rules: `overlay/.ai/knowledge/README.md`.

Then commit and push the workspace yourself:

```bash
cd "$(aiw <p> path)" && git add -A && git commit -m "workspace: first fill" && git push -u origin main
```

## 6. Link a project into your code repo (every dev, every machine)

1. The installed paths must be ignored in the code repo. If its `.gitignore` does not list them and you may not change it, ignore them locally:

```bash
cd <path to repo> && printf '%s\n' .ai CLAUDE.md AGENTS.md .claude .agents CLAUDE.local.md >> .git/info/exclude
```

2. Preview, then install:

```bash
aiw <p> install <path to repo> --dry-run
```
```bash
aiw <p> install <path to repo>
```

What it does:
- links `.ai/`, `CLAUDE.md` and `AGENTS.md` to the workspace, and copies agents and skills into `.claude/` (skills also into `.agents/skills/`, for other AI tools);
- adds two git hooks, inserted so that existing hooks (husky…) keep working:
  - `post-commit` logs commits into the task log;
  - `pre-push` shares the workspace when you push code;
- moves existing files to `workspaces/<p>/backups/<time>/` and never deletes them;
- leaves `CLAUDE.local.md`, `.claude/settings.local.json` and `.claude/worktrees/` alone. Without `--no-kb-pointer` it writes a `CLAUDE.local.md` pointing to the team KB, but only when the file does not exist yet.

Worktrees: run it once per worktree. Do not move the workspace afterwards, because the links are absolute. If you moved it, run the install again.

## 7. Upgrade a workspace made before the knowledge layer

Before, the knowledge lived in `context/03-project/architecture.md`, `codebase-map.md`, `domain.md`, `context/02-team/tech-stack.md` and `decisions/`. Now it lives in `.ai/knowledge/`. Run this once per workspace. One person does it, the others pull.

```bash
aiw <p> sync --dry-run
```
```bash
aiw <p> sync
```

This brings `know.py`, `knowledge/README.md`, `vocabulary.yaml` and the templates. Merge any `<file>.aiw-new` by hand. Then commit, so that the migration is a separate diff:

```bash
cd "$(aiw <p> path)" && git add -A && git commit -m "chore: aiw sync"
```
```bash
aiw <p> migrate knowledge --dry-run
```
```bash
aiw <p> migrate knowledge
```

The migration:
- **Refuses** when `overlay/.ai` has uncommitted changes, or when the sync has not run yet.
- **Moves** the 4 documents and every ADR. It never overwrites a file that already exists; such files are listed as `skip` for you to merge by hand.
- **Frontmatter:** `summary` comes from the `**TL;DR:**` line, and `verification` starts as `unverified`. For an ADR, `date` and `status` come from its body.
- **Links:** rewrites links in INDEX, TEAM, AGENTS, rules, plan, playbooks, governance and retros. It never touches task progress, logs, features, memory or status notes.
- **Finally** it prints what is left to do by hand and runs `know.py check`.

To do by hand afterwards:
1. Replace every `summary: TODO` with 1–2 sentences.
2. For each ADR, set `type` (architecture / incident-fix / cicd / dependency / security / process) and `affects`.
3. Compare `TEAM.md` §5 and `AGENTS.md` with the template versions (`template/overlay/.ai/TEAM.md` §5, `template/overlay/AGENTS.md`). These are seed files and are never synced.
4. Run `know.py check` again (0 errors), review the diff, commit and share.

## 8. Check the install

| Check | Command | Expect |
|---|---|---|
| Hub | `aiw doctor` | `team instance '<team>'` (or `tool repo (upstream)` for the template), no FAIL |
| Workspace ↔ code repo | `workspaces/<p>/scripts/doctor.sh <path to repo>` | `result: 0 fail`, with a `knowledge:` line (`OK`, or `WARN` with a reason) |
| Knowledge | `python3 overlay/.ai/scripts/know.py check` (in the workspace) | `0 error(s)` |
| Every project | `aiw status` | Template ✅, Knowledge column filled |

In your AI tool, opened in the code repo ([not Claude Code?](../template/docs/09-ai-tools.md)):
1. Claude Code: the first time, approve the `CLAUDE.md` import (the file lives outside the repo).
2. Ask "Read .ai/TEAM.md and tell me who I am in the team". The answer must come from the file.
3. Ask "Where is the API deployed?". It should cite `.ai/index/knowledge.md` and a file in `.ai/knowledge/`, with its verification status.
4. Type `/`: `/pj-status`, `/pj-report`, `/pj-flow` are listed.

## 9. Daily use

| Need | Command |
|---|---|
| Start of day: get teammates' changes | `aiw <p> share` (or `scripts/share.sh` in the workspace). It also rebuilds the knowledge index |
| Every project at a glance | `aiw status` · one project: `aiw <p> status` |
| Features | `aiw <p> flow board` · `aiw <p> flow next F012` |
| Template updates | `aiw sync --dry-run` → `aiw sync` |
| Tool updates from upstream (team repo) | `aiw upgrade` |
| Share team data (TEAM.md, projects.json, KB data, reports) | `aiw share --dry-run` → `aiw share` |
| Before committing to the hub | `aiw leaks` |

## 10. Troubleshooting

| Symptom | Cause → fix |
|---|---|
| `aiw: command not found` | not on PATH → `bin/aiw cli`, open a new terminal, or call `bin/aiw` |
| `no project '<p>'` | not on this machine → `aiw list`, `aiw add --all` or `aiw add --name <p> --remote …` |
| `cannot reach <url>` | URL or access → `git ls-remote <url>` with your own credentials |
| doctor: `knowledge: know.py missing` | old workspace → `aiw <p> sync` |
| doctor: `no .ai/knowledge/_meta.yaml yet` | old layout → section 7 |
| doctor: `FAIL knowledge: … error(s)` | run `know.py check` and fix the listed lines (vocabulary value, missing summary, secret-looking value) |
| `migrate: uncommitted changes` | commit or share first, so the migration is its own diff |
| A link in the code repo became a plain file (Windows) | rerun `aiw <p> install <repo>`, or turn on Developer Mode |
| `<file>.aiw-new` after sync | the file was customized → merge by hand, delete the `.aiw-new` |
| Share conflict in `progress.md` | see `template/docs/04-status-and-sync.md` |

More: `template/docs/07-troubleshooting.md`. Removing aiw from a code repo: `template/docs/05-maintenance.md`.
