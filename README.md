# ai-workspace — Shared team AI workspace template

A template for a project's "AI workspace": a separate repo holding the team's AI context (rules, plan, task status, memory, agents, skills), installed into the code repo with symlinks + git hooks. Everyone (devs, BE, managers) works with AI on **the same context** and can ask the AI for the project status.

Extracted from a production workspace used by a multi-dev web project (12/2026) — keeps the mechanics that ran in practice, drops everything project-specific (framework rules, page migration, hosting, project data).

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
    ├── README.md, SETUP.md, CLAUDE.md, install.sh, .gitignore, .gitattributes
    ├── docs/        ← 01 overview · 02 dev guide · 03 manager guide · 04 status & sync · 05 maintenance · 06 commands · 07 troubleshooting · 08 feature lifecycle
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
| Agents `code-reviewer`, `security-reviewer` | Review a diff against `.ai/rules.md` / the feature spec, and for security; report only |
| `context/`, `decisions/`, `governance/`, `playbooks/`, `templates/`, `workflows/`, `retros/` | Skeleton + sample content; 2 ADRs (separate workspace repo, task log + share) |
| Not included | Framework-specific skills / agents / rules — add your project's own under `overlay/.claude/` and `overlay/.ai/` |

All content is in English. The skills answer in the language the user writes in.

## After creating

Fill in before inviting the team (each file has `<…>` or `TODO` placeholders):

1. `overlay/.ai/TEAM.md` — project, members (the "Git username" column must match `git config user.name` on every machine), hot files.
2. `overlay/AGENTS.md` — repo overview, 5–10 mandatory rules, dev commands.
3. `overlay/.ai/rules.md`, `context/02-team/*` (tech stack, conventions, DoD), `context/03-project/*` (brief, architecture, codebase map, domain).
4. `overlay/.ai/tasks/<track>/progress.md` (task table, keep the column order) and `plan.md` (monthly assignments, MD).
5. `context/01-org/security-policy.md` — allowed AI tools, the repo's secret files.
6. `docs/05-maintenance.md` — maintainer; `scripts/doctor.sh` — project-specific checks (runtime, test tools).
7. Commit + push the workspace yourself, then install into the code repo following `SETUP.md`; `scripts/doctor.sh` → `0 fail`.

Tip: open Claude Code in the new workspace and ask it to read the code repo and draft items 2–3 (`AGENTS.md`, `codebase-map.md`, `tech-stack.md`), then review them.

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

When a workspace built from it improves a script / skill: change it in `template/`, keep the `{{…}}` variables, rerun "Testing the template". Existing workspaces do not pick up new versions automatically — compare and copy what you need (`diff -ru`).

## Feature lifecycle (design notes)

The 8 stages and their gates come from spec-driven AI toolkits, adapted to a multi-person team that shares state through git:

| Idea | Taken from | Here |
|---|---|---|
| Spec is the contract; specify → plan → tasks → implement, each a command | GitHub Spec Kit (`/speckit.specify`, `.plan`, `.tasks`, `.implement`, `specs/NNN-feature/`) | One skill per stage, `features/F<NNN>-<slug>/`, numbered folders |
| Clarify / analyze before planning | Spec Kit `/speckit.clarify`, `/speckit.analyze` | Open questions block Define; Plan readiness review as FE / BE / QA |
| Requirements → design → tasks with traceable criteria | Kiro specs (EARS requirements, `tasks.md`) | AC-n in Given / When / Then; tasks list the ACs they cover; commits carry `Task:` / `Refs: AC-n` |
| Role hand-offs, QA gate | BMAD method (analyst → PM → architect → dev → QA) | Gate owners per stage; hard gates need a named human |
| One rules file every agent reads | KB project (`AGENTS.md` as single source) | `workflows/lifecycle.md` is the only process source; skills point to it |
| Generated views are not committed | KB project (index rebuilt per machine) | Board computed by `flow.py` / `PROJECT-STATUS.md`; only sources (`STATE.md`, docs) are shared |

Deterministic checks live in `flow.py` (not in prompts), so a gate cannot be "passed" by an AI saying so.
