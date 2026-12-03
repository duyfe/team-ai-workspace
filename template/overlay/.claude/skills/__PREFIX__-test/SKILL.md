---
name: {{PREFIX}}-test
description: Stage 04 TEST of the {{PROJECT}} lifecycle — make sure every acceptance criterion of SPEC.md has a matching test with a real result (PASS / FAIL / NOT RUN, never invented), write TEST-REPORT.md with the AC coverage matrix and evidence, log defects, and run the Test gate. Use for "test F012", "check every AC is covered", "write the test report", "QA this feature".
argument-hint: F<NNN>
---

# /{{PREFIX}}-test $ARGUMENTS — 04 TEST (gate)

Best run in `{{CODE_REPO}}` (tests need the code). Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`.

## Steps

1. `$FLOW show F<NNN>` — stage `test`. Read `SPEC.md` (the AC list is the checklist), `PLAN.md` §3 test approach, `CONTRACT.md` §4 test data.
2. **Map AC → tests.** For each AC find the tests that exercise it (grep the AC ID, then the behaviour). Missing → write the test (unit / integration / E2E per PLAN) on a test task branch, or a manual test case with exact steps when automation is not practical (say why).
3. **Run** the tests and the checks of TEST-REPORT §2 (lint, full suite). Record the real result per AC with evidence: test file + case, command, short output summary, screenshot path for manual / UI checks. Cannot run (no environment, no data) → `NOT RUN` + reason. Never write `PASS` for anything you did not see pass.
4. **Adversarial extras** beyond the ACs (empty / invalid input, permissions, concurrency, large data) → note results; real bugs go to "Defects found".
5. **Write `TEST-REPORT.md`**: tested build / commit, environment, one row per AC (none missing), other checks, defects with the task that fixes them.
6. **Gate.** `$FLOW check F<NNN>`.
   - Green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-review F<NNN>`.
   - Any FAIL → `$FLOW gate F<NNN> --result REJECTED --back-to build --by <asker> --note "AC-…: <defect>"`; add a fix task row in `progress.md` (`F<NNN>-<next n>`), then rerun this skill after the fix.
   - Only `NOT RUN` left and a named person accepts it → `WAIVED` with the reason (via `/{{PREFIX}}-flow waive`).
