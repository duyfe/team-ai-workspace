---
name: {{PREFIX}}-learn
description: Stage 07 LEARN — mandatory retro (plan vs actual, gate rejections, defects, root causes, actions) and lessons written into knowledge (domain, architecture, ADRs), facts.md, rules.md; closes the feature. Use for "retro F012", "lessons learned".
argument-hint: 'F<NNN>'
---

# /{{PREFIX}}-learn — 07 LEARN (gate)

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

> **Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): no separate Learn stage — the short retro is written in `/{{PREFIX}}-ship` before its gate.

## Steps

1. `$FLOW show F<NNN>` — stage `learn`. `RETRO.md` was created by the Ship gate (missing → `$FLOW doc F<NNN> RETRO`).
2. **Facts first, no guessing:** planned MD (`PLAN.md`) vs actual (`plan.md` actuals / task notes); gate log (rejections, waivers, time per stage from dates); defects in TEST-REPORT / REVIEW-REPORT; commits and notes in `log/F<NNN>-*.md`; change requests in SPEC "Change log".
3. **Retro with people.** Ask the participants (or the owner collecting their input) what went well / wrong; do not invent opinions. Draft root causes ("why" until it is actionable) and actions with owner + due date.
4. **Knowledge updates (mandatory)** — store a lesson only if someone working from today's code would probably repeat the mistake. **Prefer something that fails by itself** over text someone must read: first ask whether a test, lint rule, type or CI check would catch it. Otherwise one line where the AI will find it, with the source `(F<NNN> retro)`; correct an existing entry rather than adding a second:
   | Lesson about | Write to |
   |---|---|
   | A mistake a machine can catch | a task to add the test / lint rule / CI check (step 5); list it in RETRO §4 with the task ID |
   | Business rule, client preference | `$AI/knowledge/domain.md` (domain term → `$AI/context/02-team/glossary.md`) |
   | How the system works (architecture, env, integration, codebase map) | the document in `$AI/knowledge/<component>/` (`know.py find`; none yet → `know.py new doc <component> <scope>`); bump `updated:`, and if it was verified set it `stale` unless someone re-verifies |
   | Trap in code / tooling / environment | `$AI/memory/facts.md` (`- [date] [tag] finding → what to do`) |
   | A rule the AI should follow when coding | `$AI/rules.md` (do / don't) |
   | A decision with trade-offs | `python3 $AI/scripts/know.py new adr "<title>" [--component C] --feature F<NNN>` (ADRs from Plan: set `accepted` once shipped) |
   | The process itself (gates, templates) | proposal for `workflows/lifecycle.md` — the maintainer decides |
   List every update in RETRO §4 with its path; nothing to store → `none — <reason>`. Then `python3 $AI/scripts/know.py check` must show 0 errors.
5. Actions that are real work → tasks in `progress.md` §3 or a new feature (`/{{PREFIX}}-flow new`).
6. **Gate.** `$FLOW check F<NNN>` green → `$FLOW gate F<NNN> --result PASS --by <asker>` → stage `done`. Share (`$WS/scripts/share.sh`).
