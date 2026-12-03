---
name: {{PREFIX}}-build
description: Stage 03 BUILD of the {{PROJECT}} lifecycle — implement one approved task (F<NNN>-n) exactly as PLAN.md and CONTRACT.md say, with every change traced to its task and acceptance criteria, tests and lint run, progress.md and the task log updated; then the Build gate when all tasks are done. Use for "build F012-2", "implement the next task of F012", "start coding F012".
argument-hint: F<NNN>-n | F<NNN>
---

# /{{PREFIX}}-build $ARGUMENTS — 03 BUILD (gate)

Runs in `{{CODE_REPO}}` (code changes). Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`. Coding rules: `AGENTS.md`, `$AI/rules.md`, `$AI/context/02-team/definition-of-done.md`.

## Preconditions (stop if any fails)

- `$FLOW show F<NNN>` → stage `build` (Plan APPROVED). Earlier stage → no code yet; say which skill comes first.
- Task given as `F<NNN>` only → pick the first ⬜ task whose dependencies are ✅, confirm with the user.
- Task row in `progress.md`: owner empty → put the asker's name + 🟡 **before** creating the branch (`TEAM.md` §4); owned by someone else → stop and ask.
- Branch `feature/<area>-F<NNN>-n` from `{{BASE_BRANCH}}` (AGENTS.md "Branch naming"). Uncommitted changes in the tree → ask first.

## Steps

1. Read the task row in `PLAN.md` (ACs, files, depends on), the matching parts of `SPEC.md` / `CONTRACT.md`, facts for the area. Propose a short plan (files to touch, tests to add); high risk → wait for the user's OK.
2. **Implement only this task.** Anything the task / ACs do not ask for = scope creep: stop and ask (`lifecycle.md` §4). A contract that does not work in practice → stop, record the question in `progress.md` §5; do not silently change the interface.
3. **Trace.** Commit messages (when the user asks you to commit): subject with the change, trailers `Task: F<NNN>-n` and `Refs: AC-…`. No AI attribution trailers. Tests name the AC they cover (`it("AC-2: …")` or a comment).
4. **Verify.** Run lint and the related tests (commands in `AGENTS.md`); report PASS / FAIL / NOT RUN with the reason. Never claim a pass you did not see.
5. **Record.** Task note in `$AI/tasks/{{TRACK}}/log/F<NNN>-n.md` (done · remaining · blocked; `/{{PREFIX}}-status note`), evidence in the `progress.md` row (PR / commit + what is left), ✅ only when the PR is merged per DoD. Non-obvious findings → `memory/facts.md`.
6. Never push, open PRs or merge unless asked.

## Gate

When every task of the feature is ✅ / ⛔: `$FLOW check F<NNN>`; green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-test F<NNN>`.
