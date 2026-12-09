---
title: Project knowledge — rules
tags: [knowledge, adr, verification, index]
updated: {{TODAY}}
---
**TL;DR:** `.ai/knowledge/` holds what is true about the system (architecture, tech stack, codebase map, env, domain, decisions) — not work status. Every file has checked frontmatter; the one-line-per-document index in `.ai/index/` is generated per machine. Look things up in the index first, open one file, and state its verification status. Only a named person marks a document `verified`.

# Project knowledge — {{PROJECT}}

> Managed by the aiw template (`aiw sync` updates this file). Project-specific values go in `vocabulary.local.yaml`.

## 1. What belongs here

| In `knowledge/` | Not here (work layer) |
|---|---|
| Architecture, components, environments, deploy flow | Project brief, milestones, risks → `context/03-project/project-brief.md` |
| Tech stack, codebase map, API, data model, integrations | Plans, MD, assignments, progress → `tasks/` |
| Business domain and rules | Team process (branches, commits, DoD, glossary) → `context/02-team/` |
| Decisions with trade-offs (ADR) | Feature documents → `features/`; quick findings → `memory/facts.md` (move stable ones here monthly) |

Never a secret value: only its name and where it lives (`secrets:` block). `know.py check` refuses secret-looking text.

## 2. Layout

```
knowledge/
├── _meta.yaml               project + components (one component = one code repo = one folder)
├── vocabulary.yaml          allowed frontmatter values (managed) · vocabulary.local.yaml: this project's additions
├── domain.md, …             project-level documents (component: project)
├── <component>/             architecture.md, tech-stack.md, codebase-map.md, env-vars.md, … + decisions/
├── decisions/               ADRs that touch several components (affects: [...]) or the whole project
└── _imports/                _sources.md (committed) · raw/, converted/ (original documents, local only)
```

## 3. Frontmatter

Document:

```yaml
title: <title>
component: <folder name, or project>
scope: architecture          # vocabulary.yaml [doc_scope]
summary: <1–2 sentences — copied into the index, write it so the index answers the question>
updated: YYYY-MM-DD
tags: [..]
environments: {prod: {runtime: cloud-run, deploy: github-actions, access_control: public, url: https://…}}   # optional
secrets: [{name: <id>, location: secret-manager, env_var: <VAR>}]                                         # optional, never values
verification:
  status: unverified         # unverified | partially-verified | verified | stale — changed only with know.py verify
```

ADR (`decisions/YYYY-MM-DD-<slug>.md`, created with `know.py new adr`):

```yaml
title: <decision>
date: YYYY-MM-DD
status: proposed             # proposed → accepted when the change is applied; rejected | deprecated | superseded
type: architecture           # vocabulary.yaml [adr_type]
summary: <problem + chosen option + main reason>
affects: [<component>, ...]  # project-level ADRs only ([] for process decisions)
feature: F012                # optional: the feature that made the decision
```

A reversed decision gets a new ADR (`supersedes:`) and the old one becomes `superseded` (`superseded_by:`) — never rewrite history in place. Syntax: a YAML subset (no anchors, tags, `|2`); `know.py check` reports anything else with its line.

## 4. Looking things up (AI and people)

1. Question about the system (env, URL, runtime, deploy, architecture, where code lives, a past decision) → read `.ai/index/knowledge.md` / `.ai/index/decisions.md` **first**. Missing or stale → `python3 .ai/scripts/know.py index`, or search with `know.py find <words>`.
2. Open only the file the index points to.
   - `verified` → answer from it, citing the path and status. Stop.
   - `unverified` / `partially-verified` / `stale` → answer, and say the status. Check the code only when asked, or when the fact decides a risky action (deploy, delete, infrastructure change).
3. Not in knowledge → say so ("knowledge has no entry for this") and propose `know.py new doc <component> <scope>`.
4. Coding → the component's `codebase-map.md` first, then the code.

## 5. Writing

- New document: `know.py new doc <component> <scope>`; new ADR: `know.py new adr "<title>" [--component C] [--feature F012]`. Fill `summary`, then `know.py check` must show 0 errors.
- Change a document when the system changes; bump `updated:`. Content changed after verification → set it back with `know.py verify <file> --status stale --by <you>` unless you re-verified it.
- `know.py verify <file> --by <name> --status verified [--against <commit>] [--note …]` records who checked it against the code. **The AI runs it only after that person says so in the conversation**, with their TEAM.md name — like approving a gate.

## 6. Commands

| Command | Does |
|---|---|
| `know.py check [--strict]` | Validate everything (ERROR → exit 1) |
| `know.py index` | Check, then write `.ai/index/` (not committed) |
| `know.py status [--json]` | Counts by status, ADRs proposed too long, old verifications, index freshness |
| `know.py find <words> [--component C] [--scope S] [--status S]` | Search the index |
| `know.py new doc …` · `know.py new adr …` | Create from `templates/knowledge/` (never overwrites) |
| `know.py verify <file> --by NAME --status …` | Record a verification (people only) |

Thresholds: ADR `proposed` > 30 days and verification > 90 days are warned; change them in `_meta.yaml` → `settings: {proposed_max_days: N, verified_max_days: N}`.
