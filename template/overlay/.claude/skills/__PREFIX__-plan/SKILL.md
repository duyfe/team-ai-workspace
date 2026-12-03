---
name: {{PREFIX}}-plan
description: Stage 02 PLAN of the {{PROJECT}} lifecycle (HARD gate) — check the spec is clear enough for FE, BE and QA, write CONTRACT.md (API / data / UI states) and PLAN.md (approach, ordered tasks F<NNN>-n with AC coverage, MD, dependencies, test approach, risks), register the tasks in progress.md, and prepare the hard gate for the Tech Lead's approval. Use for "plan F012", "split the spec into tasks", "estimate this feature", "is the spec ready to build".
argument-hint: F<NNN>
---

# /{{PREFIX}}-plan $ARGUMENTS — 02 PLAN (HARD gate)

Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`. Answer in the user's language.

## Steps

1. `$FLOW show F<NNN>` — must be at stage `plan`. Read `SPEC.md`, `$AI/context/03-project/{architecture,codebase-map}.md`, `$AI/rules.md`, related ADRs and facts. In `{{CODE_REPO}}`, look at the real code that will change (narrow grep, not a full scan).
2. **Readiness review (three hats).** For each AC ask as FE (screens, states, API needs), BE (data, endpoints, errors, permissions, migrations), QA (how to test, test data, environment). Anything unclear → **stop**: go back to the spec (`/{{PREFIX}}-flow reject F<NNN> … --back-to define`) or log a question in `progress.md` §5. Do not plan around a hole.
3. **`CONTRACT.md`** — interfaces, data, UI states, test data, each linked to ACs. No interface change → `N/A — <reason>` (lite, `lifecycle.md` §6).
4. **`PLAN.md`** — approach (where in the code, patterns reused, ADRs touched); tasks `F<NNN>-1…n` (verb + object, role, MD, ACs covered, depends on, files / area), small enough for one branch / PR each (≤ ~1 MD); test approach per AC; risks with mitigation. Every AC must appear in at least one task.
5. **Register tasks** in `$AI/tasks/{{TRACK}}/progress.md` §2: new group `### F<NNN> — <title>` with the usual columns (`ID | Task | Status | Owner · PR | Evidence / remaining`), status ⬜, owner empty unless agreed; add the group to §1 (task count, planned MD) and a row to §6 "Plan change log". Month assignments → `plan.md` only when the lead agrees.
6. **Readiness boxes** in PLAN §5: tick only what was actually confirmed (estimates by the people doing them — ask; never tick on their behalf).
7. **Hard gate.** `$FLOW check F<NNN>` must be green. Then present for approval: approach, task table, total MD, risks, open items. **The AI does not approve.** The Tech Lead says "approve" in this conversation → `$FLOW gate F<NNN> --result APPROVED --by <their name> --note "<summary>"`; otherwise tell the user who must approve and how (`/{{PREFIX}}-flow approve F<NNN>`).
8. After approval: next `/{{PREFIX}}-build F<NNN>-1`; share (`$WS/scripts/share.sh`) so devs see the tasks.
