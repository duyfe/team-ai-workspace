# aiw — team AI workspace

One tool for a team's AI work: **project workspaces** (one per real project, each its own git repo), the **feature lifecycle** (00 Requirement → 07 Learn with gates), and the **knowledge base** (architecture, env, decisions, code graph, MCP `kb-graph`). This repo is the **template**: a team clones it, runs `aiw init`, and from then on everything is `aiw …`.

## Why use aiw

AI writes code quickly. A team still has to know what was agreed, who approved it, whether it was really tested, and what was learned. aiw keeps those answers in git, next to the work.

### Problems it solves

| Problem | What aiw does | Limit |
|---|---|---|
| The AI says "done" without proof | 8 stages with gates: `flow.py` checks each stage and refuses a PASS without evidence | People still judge whether the evidence is good |
| Nobody knows who approved what | Plan, Review and Ship need a person listed in `TEAM.md` | It cannot prove who typed the name |
| Hard to see where work stands and who it waits for | Stage, owner, tasks and waiting approvals are plain files in git; `aiw status` shows every project | Only as current as what people update and share |
| Knowledge is lost with the chat | Decisions, system docs and lessons are kept in git, checked by `know.py` and read by the next session; a code graph for lookups | Someone has to verify the docs and keep them fresh |
| Client projects get mixed up | One repo and its own access rights per project; aiw never copies one project's data into another | Access rights are set on the git host, not by aiw |
| Requirements get dropped on the way | Every acceptance criterion needs a task, a test result and a code location | Only for work that goes through the stages, not for single tasks |
| Process too heavy for small work | Three sizes: a bug fix is one task row and a PR, `lite` merges gates, `full` goes through all 8 stages | Still more steps than an assistant with a rules file |
| Every project works with AI in its own way | One template for all projects, updated with `aiw sync` | Customized files are merged by hand |

**Little to depend on:** the CLI and the lifecycle need git and Python, with no server and no extra packages (the knowledge graph installs a few).

### How it compares

Scores out of 10, by kind of tool:

| Criterion | aiw | Spec-first toolkits | Role-based agent frameworks | Skill packs | Assistant + rules file | Why aiw gets this score |
|---|:-:|:-:|:-:|:-:|:-:|---|
| Approval gates | **9** | 7 | 7 | 5 | 2 | `flow.py` runs the checks; Plan, Review and Ship need a person listed in `TEAM.md`. It cannot prove who typed the name |
| Evidence before "done" | **8** | 7 | 7 | 8 | 3 | A PASS without evidence is refused; people still judge whether the evidence is good |
| Shared team progress | **9** | 5 | 8 | 3 | 2 | Tasks, owners, stages and weekly reports, shared through git |
| Several projects, kept apart | **9** | 6 | 6 | 4 | 2 | One repo per project, one overview; no project receives another's data |
| Lasting knowledge | **9** | 5 | 7 | 7 | 3 | Decisions and system docs checked by script and verified by a named person; code graph for the AI |
| Request → task → test trace | **8** | 8 | 9 | 5 | 2 | Every acceptance criterion needs a task, a test result and a code location |
| Fit for small work | **7** | 7 | 8 | 8 | 9 | Three sizes; a bug fix skips the 8 stages |
| Quick to set up | **6** | 7 | 6 | 9 | 10 | Only git and Python for the core, but a team repo and a workspace come first |
| Choice of AI assistants | **7** | 9 | 9 | 9 | 9 | Instructions and skills use the shared formats (`AGENTS.md`, `.agents/skills`); built first for Claude Code, a full feature has not been run in the others yet |
| Maturity and community | **3** | 9 | 9 | 9 | 9 | New, no public track record yet, Windows not yet tested end to end |
| **Team control (first 6)** | **8.7** | 6.3 | 7.3 | 5.3 | 2.3 | What aiw is built for |
| **Ease and adoption (last 4)** | **5.8** | 8.0 | 8.0 | 8.8 | 9.3 | Where the others are ahead |
| **Overall** | **7.5** | 7.0 | 7.6 | 6.7 | 5.1 | Plain average, no weighting |

**How to read this.** These are the aiw authors' own scores, so expect some bias. They compare what each kind of tool offers, based on aiw's code and tests and the public docs of five widely used tools (December 2026); individual tools differ. 9–10 = built in and checked by a script, or no real limits; 7–8 = built in, with limits; 5–6 = partial; 3–4 = mostly up to you; 1–2 = not offered. **Nobody has measured** whether aiw makes a team faster or its code better than these alternatives do.

**Choose aiw when** several people, or several client projects, share AI-assisted work and someone must approve it. **Choose something else when** you work alone on one repo (a skill pack is quicker to start), or you want something with a large community behind it.

## Use it

New here? Open **[docs/guide.html](docs/guide.html)** in a browser: what aiw is, install, daily use, structure and data, in Vietnamese.

Step-by-step install: **[docs/install.md](docs/install.md)** (people) · **[docs/install-ai.md](docs/install-ai.md)** (runbook for an AI agent doing it for you). Short version:

```bash
# 1. once per team: clone the template, make it the team's repo
git clone <aiw template url> ~/projects/<team>-aiw && cd ~/projects/<team>-aiw
bin/aiw init --name "<Team>" --remote <team repo url>          # this folder becomes the team repo (origin = team, upstream = template)
git add -A && git commit -m "team: init" && git push -u origin main

# 2. every teammate: clone the team repo, set up the machine
git clone <team repo url> ~/projects/<team>-aiw && cd ~/projects/<team>-aiw && bin/aiw init && bin/aiw add --all   # every team project
bin/aiw cli                                                      # optional: `aiw` everywhere (Windows: prints the PATH command)

# 3. projects: add the ones you work on, then call them by name
aiw add --name shop --remote <shop workspace repo url>          # empty remote → created from the template · remote with a workspace → cloned
aiw add --name legacy --path ~/projects/old/legacy-ai-workspace --project … --code-repo … --prefix …   # one made before aiw
aiw shop install ~/projects/shop/shop-web                       # links it into the code repo (+ knowledge pointer)
aiw shop status                                                 # git, template version, features, approvals, tasks
aiw shop flow board · aiw shop flow next F012                   # feature lifecycle of that project
```

| Command | What it does |
|---|---|
| `aiw status [--save]` · `aiw list` | Every project at a glance (+ knowledge freshness); `--save` keeps the week's report in `reports/` |
| `aiw add --all` · `aiw <p> remote <url>` | Get every team project listed in `projects.json` · give a project its remote (recorded for the team) |
| `aiw <p> status` · `flow …` · `sync` · `install <repo>` · `share` · `path` | Work on one project |
| `aiw <p> export` · `aiw <p> candidates` | Knowledge → that project (its own part only) · project lessons → knowledge |
| `aiw <p> migrate knowledge [--dry-run]` | Move an older workspace's `context/` + `decisions/` into `.ai/knowledge/` (once, after `aiw <p> sync`) |
| `aiw refresh` · `build` · `viewer` · `test` · `mcp` · `import <old KB>` | Knowledge base tools |
| `aiw share` | Share team data — knowledge, `projects.json`, `TEAM.md`, `reports/` (team repo only) |
| `aiw sync` · `aiw upgrade` | Template updates into every project · tool updates from the upstream template |
| `aiw doctor` · `aiw leaks` | Health check · scan before committing to the template |

In Claude Code (opened in the aiw folder): `/aiw-status`, `/aiw-add`, `/aiw-sync`, `/aiw-knowledge`. Inside a project's code repo: the project's own `/pj-…` skills. Codex, Cursor, Copilot and others work too: [template/docs/09-ai-tools.md](template/docs/09-ai-tools.md).

### macOS, Linux and Windows — same commands

| | macOS / Linux | Windows |
|---|---|---|
| Needs | git, Python 3.8+ | [Git for Windows](https://git-scm.com/download/win) (its bash runs the workspace scripts), Python 3.8+ from python.org (*Add to PATH*); Developer Mode recommended (real symlinks) |
| Run aiw | `bin/aiw …` (sh launcher) | `bin\aiw …` in cmd / PowerShell (`aiw.cmd`), `bin/aiw …` in Git Bash |
| Put `aiw` on PATH | `bin/aiw cli` (symlink into `~/.local/bin`) | `bin\aiw cli` prints the PowerShell command that adds `bin` to your user PATH |
| Links into a code repo | symlinks | symlinks with Developer Mode; otherwise a junction for `.ai/` and hard links for `CLAUDE.md` / `AGENTS.md` |

`aiw` runs Python in UTF-8 mode on Windows (Vietnamese text, ✅ ❌ in output), finds Git for Windows' bash itself (never WSL's), and prints venv / MCP commands with the right paths (`.venv\Scripts\python.exe`). Line endings are pinned by `.gitattributes` (`.sh`, `.py`, `bin/aiw` LF; `.cmd` CRLF), so a Windows checkout with `core.autocrlf` still runs.

## Structure

Three levels, each its own git repo. Arrows say how data moves; nothing moves any other way.

```mermaid
flowchart TB
  UP["aiw template (upstream)<br/>tooling · template/ · KB engine — no data"]
  subgraph HUB["&lt;team&gt;-aiw — team repo (after aiw init)"]
    direction TB
    BIN["bin/aiw — CLI"]
    TPL["template/ — what every workspace is made from"]
    KB["kb/knowledge-base/ — team KB<br/>engine + projects/ graph/ (shared: aiw share)"]
    TEAMF["TEAM.md · projects.json · reports/"]
    REG["hub/registry.json · STATUS.md<br/>(this machine only)"]
  end
  subgraph WS["workspaces/&lt;project&gt;/ — project workspace (own repo, own remote)"]
    direction TB
    WORK["Work layer: .ai/tasks · features · status · memory"]
    KNOW[".ai/knowledge/ — Knowledge layer<br/>_meta.yaml · domain.md · &lt;component&gt;/ · decisions/"]
    IDX[".ai/index/ — generated by know.py<br/>(never committed)"]
    SCR["scripts/ install · share · doctor · sync"]
  end
  subgraph CODE["&lt;code repo&gt; (the product)"]
    LINK[".ai/ · CLAUDE.md · AGENTS.md (links)<br/>.claude/ skills + agents, .agents/ skills (copies)<br/>git hooks post-commit · pre-push"]
  end
  UP -- "aiw upgrade" --> HUB
  TPL -- "aiw add (new) · aiw sync (managed files only)" --> WS
  KB -. "aiw &lt;p&gt; export (that project only)" .-> KNOW
  KNOW -- "know.py index" --> IDX
  WS -- "aiw &lt;p&gt; install &lt;repo&gt;" --> CODE
  CODE -- "pre-push → share.sh" --> WS
  BIN -- "aiw status (reads know.py / flow.py)" --> WS
```

| Layer | Where | Holds | Shared by |
|---|---|---|---|
| Tool | `bin/`, `template/`, `kb/knowledge-base` engine | CLI, workspace template, KB scripts / MCP / viewer | upstream → `aiw upgrade` |
| Team | team repo root | `TEAM.md`, `projects.json`, `reports/`, KB data `kb/knowledge-base/{projects,graph,_imports}` | `aiw share` |
| Work (per project) | `workspaces/<p>/overlay/.ai/` | tasks, features, status notes, memory, reports | `aiw <p> share` / pre-push hook |
| Knowledge (per project) | `workspaces/<p>/overlay/.ai/knowledge/` | architecture, env, codebase map, domain, ADRs — checked by `know.py` | same as Work (it is in the same repo) |
| Machine | `hub/`, `.ai/index/`, `.venv`, MCP config | registry, status snapshot, generated indexes | never |

Folders:

```
<team>-aiw/                            ← template clone, then the team repo after `aiw init`
├── bin/aiw, aiw.cmd, aiw.py           launchers (sh · cmd / PowerShell) + the CLI (Python 3.8+, stdlib)
├── template/                          what every project workspace is made from (see template/README.md)
├── kb/knowledge-base/                 team knowledge base: engine (scripts, kb-mcp, viewer, tests, templates)
│     └── projects/ graph/ _imports/   its data — template: never committed · team repo: shared (aiw share)
├── docs/                              guide.html (start here, Vietnamese), install guides (people · AI), design notes
├── .claude/skills/aiw-*               skills for sessions opened here
├── workspaces/<project>/              project workspaces, each its own git repo + remote (never committed here)
│     ├── scripts/ install.sh SETUP.md docs/
│     └── overlay/                     installed into the code repo
│           ├── CLAUDE.md AGENTS.md .claude/
│           └── .ai/  TEAM.md INDEX.md rules.md tasks/ features/ status/ memory/ …   (Work layer)
│                 ├── knowledge/  _meta.yaml vocabulary.yaml domain.md <code-repo>/ decisions/ _imports/
│                 ├── index/      knowledge.md decisions.md verification.md (generated, ignored)
│                 └── scripts/    flow.py (features) · know.py (knowledge)
├── hub/registry.json, STATUS.md       this machine's projects + snapshot (never committed)
├── aiw.team.json                      team repo marker (written by aiw init)
├── TEAM.md                            team repo: members, roles, who works on which project
├── projects.json                      team repo: project name → remote, KB project (aiw add; no machine paths)
└── reports/                           team repo: weekly cross-project status (aiw status --save)
```

| What | Template (this repo) | Team repo |
|---|---|---|
| Tooling, template, knowledge engine | ✔ | ✔ (updates from upstream: `aiw upgrade`) |
| Knowledge data | never committed (`.gitignore` in each data folder) | shared with `aiw share` |
| `TEAM.md`, `projects.json`, `reports/` | never exist (`aiw doctor` fails if they do) | shared with `aiw share` |
| Project workspaces | — | own repos, own remotes (`aiw add`, `aiw <p> share`) |
| Machine data, knowledge index, MCP config, venv | never | never |

Template updates reach projects through `aiw sync` (untouched files updated, customized files get `<file>.aiw-new`, project data never touched). A project never receives another project's data. Before committing to the template: `aiw leaks` (no project, repo, client org or personal path in tracked files). Moving the folder: `aiw repath --from <old>/kb`. Tests: `python3 -m unittest discover -s tests -v`.

---

## The workspace template

`template/` is also usable without the hub (`init.sh`), which is how the sections below create a workspace.

## Create a workspace for a new project

```bash
~/projects/ai-workspace/init.sh ~/projects/acme/acme-ai-workspace \
  --project "ACME portal" --code-repo acme-portal \
  --track phase1 --base-branch develop --git
```

Missing options are asked interactively (or defaulted with `--yes`). Result: a new folder with every variable replaced, `__PREFIX__` / `__TRACK__` paths renamed, `git init` done (nothing committed). Then work through [After creating](#after-creating).

| Variable | Option | Example | Used in |
|---|---|---|---|
| `{{PROJECT}}` | `--project` | `ACME portal` | Document titles, reports |
| `{{PREFIX}}` | `--prefix` | `pj` (default) → `/pj-status`, `/pj-report` | Skill names, commands. Keep the default so every project uses the same commands; change it only to avoid a clash |
| `{{CODE_REPO}}` | `--code-repo` | `acme-portal` | Default repo of the scripts (`../<code-repo>`), docs |
| `{{WS_NAME}}` | (target folder name) | `acme-ai-workspace` | Hook marker, docs |
| `{{TRACK}}` | `--track` | `phase1` → `.ai/tasks/phase1/` | Hook task log, skills, plan |
| `{{BASE_BRANCH}}` | `--base-branch` | `develop` | Branch names, PR base, "not pushed" check |
| `{{WS_BRANCH}}` | `--ws-branch` | `main` | Branch `share.sh` commits / pushes |
| `{{WS_REMOTE}}` | `--remote` | `git@host:team/acme-ai-workspace.git` | `SETUP.md`, `git remote` |
| `{{TODAY}}` | (automatic) | `2026-12-02` | Dates in frontmatter |

## Layout

```
ai-workspace/
├── README.md        ← you are here (for whoever sets up a workspace)
├── init.sh          ← creates a new workspace from template/
└── template/        ← complete workspace, still holding {{…}} variables and __PREFIX__ / __TRACK__ names
    ├── README.md, SETUP.md, AGENTS.md, CLAUDE.md, install.sh, .gitignore, .gitattributes
    ├── docs/        ← 01 overview · 02 dev guide · 03 manager guide · 04 status & sync · 05 maintenance · 06 commands · 07 troubleshooting · 08 feature lifecycle · 09 AI tools
    ├── scripts/     ← sync.sh, share.sh, doctor.sh, merge-table-rows.py, hooks/post-commit, hooks/pre-push
    └── overlay/     ← installed into the code repo: CLAUDE.md, AGENTS.md, .claude/{agents,skills}, .ai/
```

Per-file detail: `template/README.md` (the workspace's own README once created).

## What the template contains

| Part | Notes |
|---|---|
| `install.sh`, `sync.sh`, `share.sh`, `doctor.sh`, 2 git hooks, `merge-table-rows.py` | Generic. `doctor.sh` has a "project-specific checks" block to extend and warns about unreplaced variables |
| `TEAM.md`, `INDEX.md`, `STATUS.md` + `status/<name>.md`, `memory/facts.md` | Skeleton with sample data — sample members An / Binh / Chi, replace with real people |
| `PROJECT-STATUS.md` + preloaded summary | Generated per machine by the status skill (created from its layout when missing), never committed |
| `tasks/<track>/progress.md`, `plan.md`, `log/`, `runs/` | Keep the column order of the progress §2 tables: the hook reads them |
| Skills `/pj-status`, `/pj-report` (default prefix) | Status Q&A, snapshot, weekly report, task notes; end-of-day wrap-up |
| Feature lifecycle: `workflows/lifecycle.md`, `features/`, `templates/feature/`, `scripts/flow.py`, `CHANGELOG.md` | 8 stages (00 Requirement → 07 Learn) with soft gates and hard gates (Plan, Review, Ship); `flow.py` creates feature folders, keeps the board, runs gate checks and is the only writer of stage / gate log |
| Skills `/pj-flow` + `/pj-req`, `-define`, `-plan`, `-build`, `-test`, `-review`, `-ship`, `-learn` | Board and gates; one skill per stage, each ending with the gate (the AI never approves hard gates) |
| Agents `code-reviewer`, `security-reviewer`, `evidence-checker` | Review a diff against `.ai/rules.md` / the feature spec, and for security; check each AC and must-fix finding against the code in a fresh context; report only |
| `knowledge/` + `scripts/know.py` | System knowledge with checked frontmatter (vocabulary, verification by a named person, ADRs with status + summary) and a generated index — rules in `overlay/.ai/knowledge/README.md`; 2 ADRs (separate workspace repo, task log + share) |
| `context/`, `governance/`, `playbooks/`, `templates/`, `workflows/`, `retros/` | Skeleton + sample content |
| Not included | Framework-specific skills / agents / rules — add your project's own under `overlay/.claude/` and `overlay/.ai/` |

All content is in English. The skills answer in the language the user writes in.

## After creating

Fill in before inviting the team (each file has `<…>` or `TODO` placeholders):

1. `overlay/.ai/TEAM.md` — project, members (the "Git username" column must match `git config user.name` on every machine), hot files.
2. `overlay/AGENTS.md` — repo overview, 5–10 mandatory rules, dev commands.
3. `overlay/.ai/rules.md`, `context/02-team/*` (conventions, DoD), `context/03-project/project-brief.md`; knowledge: `overlay/.ai/knowledge/_meta.yaml` (repo URL, devs), `domain.md`, `<code-repo>/{architecture,codebase-map,tech-stack}.md` — then `python3 overlay/.ai/scripts/know.py check` must pass.
4. `overlay/.ai/tasks/<track>/progress.md` (task table, keep the column order) and `plan.md` (monthly assignments, MD).
5. `context/01-org/security-policy.md` — allowed AI tools, the repo's secret files.
6. `docs/05-maintenance.md` — maintainer; `scripts/doctor.sh` — project-specific checks (runtime, test tools).
7. Commit + push the workspace yourself, then install into the code repo following `SETUP.md`; `scripts/doctor.sh` → `0 fail`.

Tip: open Claude Code in the new workspace and ask it to read the code repo and draft items 2–3 (`AGENTS.md`, `knowledge/<code-repo>/codebase-map.md`, `tech-stack.md`), then review them.

## Testing the template

```bash
~/projects/ai-workspace/init.sh /tmp/demo-ai-workspace --yes --project Demo --code-repo demo-app --git
```

Create a fake code repo `demo-app` next to it (`git init`), run `install.sh`, `doctor.sh`, commit on a branch `feature/x-A-1` → check `overlay/.ai/tasks/main/log/A-1.md`.

Automated tests of the feature lifecycle script (`flow.py`: numbering, gate checks per stage, hard gates, who may approve, board) — stdlib only, builds a workspace with `init.sh` in a temp folder:

```bash
python3 -m unittest discover -s tests -v
```

Run them after any change to `flow.py`, the feature templates (`overlay/.ai/templates/feature/`) or `init.sh`. A rule changed in `workflows/lifecycle.md` §3 → change the check in `flow.py` and its test together.

## Updating the template

When a workspace built from it improves a script / skill: change it in `template/`, keep the `{{…}}` variables, run the tests, commit. Children registered in a hub pick it up with `bin/aiw sync <slug>` (customized files get `<file>.aiw-new`); a file that should become template-managed goes into `template/.aiw-managed`. Workspaces made without the hub: `bin/aiw adopt` them first.

## Feature lifecycle (design notes)

The 8 stages and their gates come from spec-driven AI toolkits, adapted to a multi-person team that shares state through git:

| Idea | Taken from | Here |
|---|---|---|
| Spec is the contract; specify → plan → tasks → implement, each a command | GitHub Spec Kit (`/speckit.specify`, `.plan`, `.tasks`, `.implement`, `specs/NNN-feature/`) | One skill per stage, `features/F<NNN>-<slug>/`, numbered folders |
| Clarify / analyze before planning | Spec Kit `/speckit.clarify`, `/speckit.analyze` | Open questions block Define; Plan readiness review as FE / BE / QA |
| Requirements → design → tasks with traceable criteria | Kiro specs (EARS requirements, `tasks.md`) | AC-n in Given / When / Then; tasks list the ACs they cover; commits carry `Task:` / `Refs: AC-n` |
| Role hand-offs, QA gate | BMAD method (analyst → PM → architect → dev → QA) | Gate owners per stage; hard gates need a named human |
| One rules file every agent reads | KB project (`AGENTS.md` as single source) | `workflows/lifecycle.md` is the only process source; skills point to it |
| Questions with a recommended answer, gap scan | Spec Kit `/speckit.clarify`, [mattpocock/skills](https://github.com/mattpocock/skills) `grilling` | `-define` steps 4–5 |
| SPEC / CONTRACT / PLAN consistency | Spec Kit `/speckit.analyze` | `-plan` step 6 |
| Failing test first, one AC at a time; tests at public interfaces | mattpocock/skills `tdd` | `-build` step 2 |
| Root cause before fix; evidence before "done" | [obra/superpowers](https://github.com/obra/superpowers) `systematic-debugging`, `verification-before-completion` | `-build/debugging.md`; `flow.py` refuses a PASS without evidence |
| Official docs of the installed version; rollback trigger | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) `source-driven-development`, `shipping-and-launch` | `-build` step 2; PLAN §6, `-ship` step 2 |
| Spec check by a separate agent; disprove findings | [trailofbits/skills](https://github.com/trailofbits/skills) `spec-to-code-compliance`, `fp-check` (ideas only, CC BY-SA) | Agent `evidence-checker` |
| Lesson as a test before a document | [compound-engineering](https://github.com/EveryInc/compound-engineering-plugin) `ce-compound` | `-learn` step 4 |
| Generated views are not committed | KB project (index rebuilt per machine) | Board computed by `flow.py` / `PROJECT-STATUS.md`; only sources (`STATE.md`, docs) are shared |

Deterministic checks live in `flow.py` (not in prompts), so a gate cannot be "passed" by an AI saying so. The practices above are rewritten briefly inside the stage skills, not installed as extra skill packs: those bring their own plan folders and flow, and long or numerous skills tend to help less ([SkillsBench](https://arxiv.org/html/2602.12670v1)).
