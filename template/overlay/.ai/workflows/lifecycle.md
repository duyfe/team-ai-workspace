---
title: Feature lifecycle — 8 stages with gates
tags: [process, lifecycle, gate, spec, plan, test, review, release, retro]
updated: {{TODAY}}
status: active
---
**TL;DR:** Every feature / change request moves through 8 stages (00 Requirement → 07 Learn) in `.ai/features/F<NNN>-<slug>/`. Each stage ends at a gate: a **gate** (soft) passes when the checks pass, or a named person waives the gaps; a **hard gate** (Plan, Review, Ship) needs all checks green **and** an APPROVED record from a named person — the AI never approves. `python3 .ai/scripts/flow.py` runs the checks and keeps the board. Skills: `/{{PREFIX}}-flow` (board, next step, gates) + one skill per stage.

# Feature lifecycle — {{PROJECT}}

> This file is the **only source** of the process. Skills, docs and agents link here instead of repeating it. Change the process here (PR in `{{WS_NAME}}`), then adjust `flow.py` checks if a rule changes.
> Inspired by spec-driven toolkits (GitHub Spec Kit: specify → plan → tasks → implement; Kiro specs; BMAD story files): the spec is the contract, code traces back to it, gates stop drift.

## 1. The 8 stages

| # | Stage | Gate | Goal | Output (in `features/F<NNN>-<slug>/`) | Skill | Exit owner (A) |
|---|---|---|---|---|---|---|
| 00 | REQUIREMENT | gate · optional | Record the client's request **verbatim**. Not confirmed by the client → no spec yet | `REQ-<NNN>.md` | `/{{PREFIX}}-req` | CTL / PM |
| 01 | DEFINE | gate | Turn the request into a spec with **testable acceptance criteria** (AC) and a risk rating | `SPEC.md` | `/{{PREFIX}}-define` | CTL / PM |
| 02 | PLAN | **hard gate** | Check the spec is clear enough for FE, BE and QA; agree the contract; split into ordered tasks | `CONTRACT.md` · `PLAN.md` + task rows in `progress.md` | `/{{PREFIX}}-plan` | Tech Lead |
| 03 | BUILD | gate | AI implements the approved plan task by task; every change states its source (task + AC) | build status = the feature's task rows in `progress.md` + `log/<TASK>.md` | `/{{PREFIX}}-build` | Dev |
| 04 | TEST | gate | Every AC has a matching test with a real result — no AC left out | `TEST-REPORT.md` | `/{{PREFIX}}-test` | QA / Dev |
| 05 | REVIEW | **hard gate** | Check against the spec, adversarial review, security check (`security-reviewer`, strongest model, only when risk / sensitive area — skill §3); every finding has a clear verdict | `REVIEW-REPORT.md` | `/{{PREFIX}}-review` | Reviewer (not the author) |
| 06 | SHIP | **hard gate** | Verify every gate passed, summarise the change. **A person decides the release** | entry in `.ai/CHANGELOG.md` | `/{{PREFIX}}-ship` | CTL / PM |
| 07 | LEARN | gate | Retro is mandatory. Business and system lessons go back into project knowledge | `RETRO.md` + updates to `knowledge/` (documents, ADRs), `memory/facts.md`, `rules.md` | `/{{PREFIX}}-learn` | Feature owner |

Stage values in `STATE.md`: `requirement → define → plan → build → test → review → ship → learn → done` (also `dropped`). A feature created without a request file starts at `define`. Not every piece of work is a feature, and small features merge stages: size 0 / `lite` / `full` in §6.

## 2. Gates

| Kind | Stages | Passes when | Results allowed |
|---|---|---|---|
| **Gate** (soft) | 00, 01, 03, 04, 07 (`lite`: 00, 03, 04+05) | `flow.py check` is all green → `PASS`; or a named team member accepts the gaps → `WAIVED` with the reason | `PASS`, `WAIVED`, `REJECTED` |
| **Hard gate** | 02, 05, 06 (`lite`: 01+02, 06+07) | `flow.py check` is all green **and** a named person approves → `APPROVED`. No waiver | `APPROVED`, `REJECTED` |

Rules:
1. Gates are recorded only with `flow.py gate` (it re-runs the checks, writes the "Gate log" row in `STATE.md` and moves the stage). Never edit `stage:` by hand.
2. **The AI never approves or waives on its own.** `APPROVED` / `WAIVED` are written only after that person says so in the conversation (or in a PR / chat message they point to), with `--by <their TEAM.md name>`. `PASS` may be recorded by the AI for the person running the session.
3. Hard-gate approvers: Plan → Tech Lead (CTL / PM agrees the scope); Review → a reviewer who did not write the code; Ship → CTL / PM (the person accountable to the client).
4. `REJECTED --back-to <stage>` sends the feature back (e.g. Test FAIL → `build`, Review must-fix → `build`, scope changed → `define`). Earlier outputs stay; fix them, rerun the gate.
5. A gate passed earlier is invalid when its input changes: SPEC changed after Plan → back to `define` (§5).

## 3. Gate checklists (what `flow.py check` verifies, plus what people judge)

| Stage | Automatic checks (`flow.py check`) | Human judgement |
|---|---|---|
| 00 Requirement | `REQ-<NNN>.md` exists; "Verbatim request" not empty; `Client confirmed: yes` | Is it really what the client said (no paraphrase)? |
| 01 Define | `SPEC.md` has no `<…>` / `TODO` placeholders; ≥1 `**AC-n**`; risk `Level: low\|medium\|high`; no unchecked item under "Open questions"; links the REQ when one exists | Each AC is testable (Given / When / Then, observable result); scope / out-of-scope clear; gaps asked with a recommended answer, never filled silently |
| 02 Plan | `CONTRACT.md` + `PLAN.md` without placeholders; ≥1 task `F<NNN>-n`; every AC of SPEC appears in PLAN; every task has a row in `progress.md`; all "Readiness" boxes ticked (FE / BE / QA) | SPEC, CONTRACT and PLAN do not contradict each other; order and dependencies make sense; release and rollback (PLAN §6) realistic; estimates agreed by the people doing them; high risk has a mitigation |
| 03 Build | Every task of the feature in `progress.md` is ✅ or ⛔, at least one ✅ | PRs merged / reviewed per DoD (`context/02-team/definition-of-done.md`); each test was seen failing before the code, or the reason why not is stated |
| 04 Test | `TEST-REPORT.md` has a row for **every** AC of SPEC, all `PASS` (a `FAIL` or `NOT RUN` blocks; only a person may waive `NOT RUN` with a reason); every `PASS` has evidence (empty or just "ok" blocks) | Tests really exercise the AC; evidence is real output |
| 05 Review | `REVIEW-REPORT.md` without placeholders; every AC `met` in "Spec compliance", with where; "Security" section filled; every finding has a verdict; no `must` finding left other than `Fixed` / `False positive`, each with a note (commit / reason) | Adversarial: what breaks it, what was not asked but matters. ACs and `must` findings are checked by an agent that did not see the code being written (`evidence-checker`) |
| 06 Ship | Gates 01–05 passed (Plan, Review approved); `.ai/CHANGELOG.md` has an entry with the feature ID | Go / no-go, release window, rollback path and trigger, who watches, client communication |
| 07 Learn | `RETRO.md` without placeholders; "Knowledge updates" lists ≥1 item (or `none — <reason>`) | Lessons are specific; a test / lint rule / CI check when a machine can catch it, otherwise stored where the AI will find them next time |

## 4. Traceability (every change states its source)

- IDs: feature `F<NNN>` (folder `features/F<NNN>-<slug>/`), request `REQ-<NNN>`, criteria `AC-n` (per feature), tasks `F<NNN>-n`, review findings `R-n`.
- Tasks of a feature live in `tasks/{{TRACK}}/progress.md` §2 under the group `### F<NNN> — <feature title>` (columns unchanged) — `progress.md` stays the only place for task status; `PLAN.md` holds the detail (ACs covered, files, dependencies).
- Branch `feature/<area>-F<NNN>-n`; commit trailer `Task: F<NNN>-n` and `Refs: AC-2, AC-3` (the hook logs commits into `log/F<NNN>-n.md`).
- Code that no task / AC asks for = scope creep: the AI stops and asks (add an AC through change control, or drop it).

## 5. Change control

| Change | What happens |
|---|---|
| Client changes the request before Plan is approved | Update `REQ` (new verbatim block, dated) and `SPEC`; re-run the Define gate |
| Client changes the request after Plan is approved | `flow.py gate F<NNN> --result REJECTED --back-to define --by <name> --note "CR: …"`; update SPEC "Change log", re-plan, re-approve Plan. Tasks already done stay ✅ if still valid |
| A task needs work outside its AC during Build | Stop, record a question in `progress.md` §5 (Decisions), continue only after the answer |
| Bug found in Test / Review | `REJECTED --back-to build`; fix in a task (`F<NNN>-n` new row or `flow.py reopen F<NNN>-n`), re-test |

### Work on a finished task (✅, maybe archived)

| Situation | Do | Why |
|---|---|---|
| Small fix, same scope, **not released yet** | `python3 .ai/scripts/flow.py reopen <TASK> --by <name> --note "<why>"` → 🟡, row and log come back from the archive | One timeline for one piece of work |
| New behaviour, or anything **after release** | New task (`A-7`, commit trailer `Refs: A-1`); a client request → new feature with `related: F<NNN>` in its SPEC frontmatter | The finished task / feature keeps the evidence it was accepted with |
| Bug after release | Fix task or hotfix (§6) referencing the original task / feature | Same |
| Feature already `done` / `dropped` | **Never reopen** its tasks or the feature (`reopen` refuses) — new feature or fix task | Gate log (Test, Review, Ship approvals) must stay true for the code it approved |

## 6. Size: which work goes through the lifecycle

Pick the size when the work arrives (CTL / PM proposes, Tech Lead confirms); it is stored as `size:` in `STATE.md` and can change only before Build (`flow.py size F<NNN> lite|full --by … --note …`).

| Size | When | Stages and gates | Approvals |
|---|---|---|---|
| **0 — task** (no feature) | Bug, chore, refactor, migration task, ≤ 0.5 MD, no new behaviour for users | None: a row in `progress.md`, branch, PR reviewed per DoD — as before | PR review only |
| **1 — `lite`** | ≤ ~3 MD, risk low, one person, no new interface between FE / BE | 4 touches: **Define+Plan** (one hard gate: SPEC + PLAN, CONTRACT optional) → Build → **Test+Review** (one gate) → **Ship+Learn** (one hard gate: CHANGELOG + short RETRO) | 2 (Tech Lead, CTL / PM) |
| **2 — `full`** | Client request with acceptance, risk medium / high, > ~3 MD, several people or a new interface | All 8 stages, §1–§3 | 3 (Tech Lead, reviewer, CTL / PM) |

Rules:
- When in doubt between 1 and 2, pick `full`; a feature that grows past the `lite` limits during Define / Plan switches with `flow.py size … full`.
- `lite` keeps the same checks (`flow.py` runs the merged stages' checks together); only the number of separate stops and approvals goes down. Review in `lite` is the AI review + the PR reviewer; there is no separate review approval.
- Hotfix in production: size 0 under the incident process (fix task + PR review); if it changes behaviour, open a `lite` feature afterwards to record SPEC / tests / retro.
- `/{{PREFIX}}-flow next F<NNN>` runs the stages in a row and stops only at a hard gate, an open question or a check it cannot satisfy — people only answer questions and approve.

## 7. Who sees what

| Need | Where |
|---|---|
| All features and their stage | `/{{PREFIX}}-flow` (board) or `python3 .ai/scripts/flow.py board` |
| One feature: stage, gate log, tasks, what is missing | `/{{PREFIX}}-flow F<NNN>` · `flow.py show F<NNN>` |
| Without AI, on the workspace remote | `features/F<NNN>-*/STATE.md` (stage + gate log), weekly report "Features" section |
| Project picture | `/{{PREFIX}}-status` — `PROJECT-STATUS.md` §1b "Features by stage" |

## 8. Not delegated to the AI

Approving hard gates, waiving soft gates, confirming a client request, deciding scope / priority, releasing, communicating officially with the client (the AI drafts only).
