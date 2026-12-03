# INDEX.md — Document index

> The AI reads this file to know **which file to open**, instead of searching or reading everything.
> Exactly **one line** per document. Add a line when creating a file; mark `~~strikethrough~~` when a file is superseded.
> Paths are relative to the `{{CODE_REPO}}` root (in the workspace: `overlay/.ai/…`). Updated: {{TODAY}}

## Read first (every session)
| File | Content | Read when |
|---|---|---|
| `.ai/TEAM.md` | Team, roles, shared rules | Always (preloaded) |
| `.ai/PROJECT-STATUS-SUMMARY.md` | ≤2K-character summary of PROJECT-STATUS (AI-generated, not committed) | Always (preloaded) — not enough to answer status questions |
| `.ai/PROJECT-STATUS.md` | Project status: milestones, % done, MD, by person, waiting on client, risks (AI-managed, not committed) | Any "how are we doing" question — `/{{PREFIX}}-status` |
| `.ai/STATUS.md` → `.ai/status/<name>.md` | Each person's latest sessions: done, in progress, next (not preloaded) | Asking what someone did / is doing |
| `.ai/memory/facts.md` | Non-obvious findings, by tag | Before changing code / business logic |

## Code & rules
| File | Content | Read when |
|---|---|---|
| `AGENTS.md` | Repo overview, mandatory rules, dev commands | Any coding (preloaded) |
| `.ai/rules.md` | Detailed coding rules | Writing / reviewing code |

## Feature lifecycle (00 Requirement → 07 Learn)
| File | Content | Read when |
|---|---|---|
| `.ai/workflows/lifecycle.md` | **The process**: 8 stages, gates / hard gates, checklists, traceability, change control | Any feature work, any gate |
| `.ai/features/README.md` | Layout of a feature folder | Creating / finding a feature |
| `.ai/features/F<NNN>-<slug>/STATE.md` | Stage + gate log of one feature (written by `flow.py`) | "Where is feature X?" |
| `.ai/features/F<NNN>-<slug>/{REQ-<NNN>,SPEC,CONTRACT,PLAN,TEST-REPORT,REVIEW-REPORT,RETRO}.md` | Stage outputs | Working on that stage |
| `.ai/templates/feature/*` | Templates of the stage outputs (used by `flow.py`) | Changing a template |
| `.ai/scripts/flow.py` | `new`, `board`, `show`, `check`, `gate`, `doc`, `drop` | Board, gate checks |
| `.ai/CHANGELOG.md` | Released changes by feature (stage 06) | Release notes, "what shipped" |

## {{TRACK}}
| File | Content | Read when |
|---|---|---|
| `.ai/tasks/{{TRACK}}/progress.md` | **The only place** for task status, decisions in §5 | Claiming a task, reporting done |
| `.ai/tasks/{{TRACK}}/plan.md` | Who does what this month, MD budget, milestones, out of scope | Start of month, estimating |
| `.ai/tasks/{{TRACK}}/progress-archive.md`, `log/archive/` | Finished tasks moved out by `flow.py archive` — read only for a question about an old task | "How was task X done?" |
| `.ai/tasks/{{TRACK}}/log/<TASK>.md` | Task timeline: commits (written by the hook) + status notes | "How far is task X?", reports by person |
| `.ai/tasks/{{TRACK}}/runs/<name>/` | Results of skill runs / long procedures (reports, analyses) | How something was tested |
| `.ai/reports/weekly/<year>-W<week>.md` | Weekly reports — the status readable on the remote without AI | Last week's work, comparing weeks |

## Context
| File | Content | Read when |
|---|---|---|
| `.ai/context/01-org/security-policy.md` | Data levels, allowed AI tools | Handling client data, env |
| `.ai/context/01-org/data-handling.md` | Redacting sensitive data before giving it to AI | Pasting logs, env, client content |
| `.ai/context/02-team/tech-stack.md` | Runtime / framework / library versions, what is not used | Adding a library, choosing technology |
| `.ai/context/02-team/coding-conventions.md` | Branches, commits, PRs, comments | Writing code, opening PRs |
| `.ai/context/02-team/definition-of-done.md` | Done criteria for a task | Reporting done |
| `.ai/context/02-team/glossary.md` | Terms, abbreviations | Unknown word |
| `.ai/context/03-project/project-brief.md` | Goals, scope, milestones, risks | Understanding the project, planning |
| `.ai/context/03-project/architecture.md` | Components, build / deploy flow, environments | Build, deploy, multi-module changes |
| `.ai/context/03-project/codebase-map.md` | Which folder does what, where to change X | Finding where to edit |
| `.ai/context/03-project/domain.md` | Business domain, domain terms, business rules | Changing business logic |

## Decisions
| File | Content | Read when |
|---|---|---|
| `.ai/decisions/adr-0000-template.md` | ADR template | Writing a new ADR |
| `.ai/decisions/adr-0001-shared-ai-workspace.md` | The AI workspace is a separate repo, linked / copied into the code repo | Changing install / sharing |
| `.ai/decisions/adr-0002-task-log-on-commit-and-share.md` | Several devs: task log on commit, share on push, row-level merge | Changing how status is recorded / synced |

## Working tools
| File | Content | Read when |
|---|---|---|
| `.ai/playbooks/README.md` | Shared playbooks / commands / agents | Starting a familiar kind of work |
| `.ai/workflows/ai-workflow-map.md` | What people / AI do at each step | Unsure how far the AI may go |
| `.ai/templates/*` | PR, bug, handoff templates; `feature/` = lifecycle documents | Creating a new document |
| `.ai/governance/*` | AI usage policy, review checklist for AI code | Reviewing AI code, handling data |
| `.ai/retros/metrics.md` | Actual MD, quality metrics | Month end, retro |
| `.claude/agents/*`, `.claude/skills/*` | Shared agents (`code-reviewer`, `security-reviewer`) and skills (`/{{PREFIX}}-status`, `/{{PREFIX}}-report`, `/{{PREFIX}}-flow` + one per stage) | Which agent does what |

## Search by tag
```bash
grep -rl "tags:.*<tag>" .ai/context .ai/decisions
grep "\[<tag>\]" .ai/memory/facts.md
```
