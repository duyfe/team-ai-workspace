---
name: {{PREFIX}}-test
description: Stage 04 TEST — every AC of SPEC.md mapped to a test with a real PASS / FAIL / NOT RUN result, TEST-REPORT.md, defects, Test gate. Use for "test F012", "check AC coverage", "test report".
argument-hint: 'F<NNN>'
---

# /{{PREFIX}}-test — 04 TEST (gate)

Best run in `{{CODE_REPO}}` (tests need the code). 
**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

## Steps

1. `$FLOW show F<NNN>` — stage `test`. Read `SPEC.md` (the AC list is the checklist), `PLAN.md` §3 test approach, `CONTRACT.md` §4 test data.
2. **Map AC → tests.** For each AC find the tests that exercise it (grep the AC ID, then the behaviour). Missing → write the test (unit / integration / E2E per PLAN) on a test task branch, or a manual test case with exact steps when automation is not practical (say why).
3. **Run** the tests and the checks of TEST-REPORT §2 (lint, full suite). Record the real result per AC with evidence: test file + case, command, short output summary, screenshot path for manual / UI checks. Cannot run (no environment, no data) → `NOT RUN` + reason. Never write `PASS` for anything you did not see pass; `flow.py` refuses a `PASS` whose Evidence cell is empty or just "ok". A test that passed the first time it ran proves little: check that its assertion would fail if the behaviour were wrong.
4. **Adversarial extras** beyond the ACs (empty / invalid input, permissions, concurrency, large data) → note results; real bugs go to "Defects found". Cause not obvious → follow `.claude/skills/{{PREFIX}}-build/debugging.md` (workspace: `overlay/.claude/…`) and record the cause, not only the symptom.
5. **Write `TEST-REPORT.md`**: tested build / commit, environment, one row per AC (none missing), other checks, defects with the task that fixes them.
**Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): after step 5 continue with `/{{PREFIX}}-review` steps 1–5 in this session (`REVIEW-REPORT.md` already exists); the gate below then covers Test+Review and is a normal gate (PASS when green; the PR reviewer still reviews per DoD).
6. **Gate.** `$FLOW check F<NNN>`.
   - Green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-review F<NNN>`.
   - Any FAIL → `$FLOW gate F<NNN> --result REJECTED --back-to build --by <asker> --note "AC-…: <defect>"`; add a fix task row in `progress.md` (`F<NNN>-<next n>`), then rerun this skill after the fix.
   - Only `NOT RUN` left and a named person accepts it → `WAIVED` with the reason (via `/{{PREFIX}}-flow waive`).
