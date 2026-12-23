---
name: {{PREFIX}}-plan
description: Stage 02 PLAN (hard gate) — FE/BE/QA readiness check, CONTRACT.md, PLAN.md with ordered tasks F<NNN>-n covering every AC, task rows in progress.md, ready for Tech Lead approval. Use for "plan F012", "split into tasks", "estimate".
argument-hint: 'F<NNN>'
---

# /{{PREFIX}}-plan — 02 PLAN (HARD gate)

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

> **Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): there is no separate Plan stage — these steps run inside `/{{PREFIX}}-define`.

## Steps

1. `$FLOW show F<NNN>` — must be at stage `plan`. Read `SPEC.md`, `$AI/knowledge/<component>/{architecture,codebase-map}.md`, `$AI/rules.md`, related ADRs (`$AI/index/decisions.md`, `know.py find <topic>`) and facts. In `{{CODE_REPO}}`, look at the real code that will change (narrow grep, not a full scan).
2. **Readiness review (three hats).** For each AC ask as FE (screens, states, API needs), BE (data, endpoints, errors, permissions, migrations), QA (how to test, test data, environment). Anything unclear → **stop**: go back to the spec (`/{{PREFIX}}-flow reject F<NNN> … --back-to define`) or log a question in `progress.md` §5. Do not plan around a hole.
3. **`CONTRACT.md`** — interfaces, data, UI states, test data, each linked to ACs. No interface change → `N/A — <reason>` (lite, `lifecycle.md` §6).
4. **`PLAN.md`** — approach (where in the code, patterns reused, ADRs touched); tasks `F<NNN>-1…n` (verb + object, role, MD, ACs covered, depends on, files / area), small enough for one branch / PR each (≤ ~1 MD); test approach per AC (level, and the public interface it is tested through); risks with mitigation; §6 release and rollback (`N/A — <reason>` when a plain revert is enough). Every AC must appear in at least one task.
5. **Register tasks** in `$AI/tasks/{{TRACK}}/progress.md` §2: new group `### F<NNN> — <title>` with the usual columns (`ID | Task | Status | Owner · PR | Evidence / remaining`), status ⬜, owner empty unless agreed; add the group to §1 (task count, planned MD) and a row to §6 "Plan change log". Month assignments → `plan.md` only when the lead agrees.
6. **Consistency, then readiness.** Reread `SPEC.md`, `CONTRACT.md` and `PLAN.md` against each other: same names, fields, limits and error cases everywhere; no task without an AC; nothing the SPEC puts out of scope; order respects the dependencies; no conflict with `rules.md` or an accepted ADR. Fix CONTRACT / PLAN yourself; a problem in the SPEC → step 2. Say what you found, "none" included.
   **Readiness boxes** in PLAN §5: tick only what was actually confirmed (estimates by the people doing them — ask; never tick on their behalf).
7. **Hard gate.** `$FLOW check F<NNN>` must be green. Then present for approval: approach, task table, total MD, risks, open items. **The AI does not approve.** The Tech Lead says "approve" in this conversation → `$FLOW gate F<NNN> --result APPROVED --by <their name> --note "<summary>"`; otherwise tell the user who must approve and how (`/{{PREFIX}}-flow approve F<NNN>`).
8. After approval: next `/{{PREFIX}}-build F<NNN>-1`; share (`$WS/scripts/share.sh`) so devs see the tasks.
