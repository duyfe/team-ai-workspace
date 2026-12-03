---
name: {{PREFIX}}-learn
description: Stage 07 LEARN — mandatory retro (plan vs actual, gate rejections, defects, root causes, actions) and lessons written into domain.md, facts.md, rules.md, ADRs; closes the feature. Use for "retro F012", "lessons learned".
argument-hint: 'F<NNN>'
---

# /{{PREFIX}}-learn $ARGUMENTS — 07 LEARN (gate)

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `FLOW="python3 $AI/scripts/flow.py"` · `WS` = workspace root · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

> **Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): no separate Learn stage — the short retro is written in `/{{PREFIX}}-ship` before its gate.

## Steps

1. `$FLOW show F<NNN>` — stage `learn`. `RETRO.md` was created by the Ship gate (missing → `$FLOW doc F<NNN> RETRO`).
2. **Facts first, no guessing:** planned MD (`PLAN.md`) vs actual (`plan.md` actuals / task notes); gate log (rejections, waivers, time per stage from dates); defects in TEST-REPORT / REVIEW-REPORT; commits and notes in `log/F<NNN>-*.md`; change requests in SPEC "Change log".
3. **Retro with people.** Ask the participants (or the owner collecting their input) what went well / wrong; do not invent opinions. Draft root causes ("why" until it is actionable) and actions with owner + due date.
4. **Knowledge updates (mandatory)** — each lesson goes where the AI will find it next time, one line each, with the source `(F<NNN> retro)`:
   | Lesson about | Write to |
   |---|---|
   | Business rule, client preference, domain term | `$AI/context/03-project/domain.md` / `glossary.md` |
   | Trap in code / tooling / environment | `$AI/memory/facts.md` (`- [date] [tag] finding → what to do`) |
   | A rule the AI should follow when coding | `$AI/rules.md` (do / don't) |
   | A decision with trade-offs | new ADR in `$AI/decisions/` (+ `INDEX.md` line) |
   | The process itself (gates, templates) | proposal for `workflows/lifecycle.md` — the maintainer decides |
   List every update in RETRO §4 with its path; nothing to store → `none — <reason>`.
5. Actions that are real work → tasks in `progress.md` §3 or a new feature (`/{{PREFIX}}-flow new`).
6. **Gate.** `$FLOW check F<NNN>` green → `$FLOW gate F<NNN> --result PASS --by <asker>` → stage `done`. Share (`$WS/scripts/share.sh`).
