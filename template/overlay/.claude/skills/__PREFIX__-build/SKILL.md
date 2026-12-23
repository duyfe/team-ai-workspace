---
name: {{PREFIX}}-build
description: Stage 03 BUILD — implement one approved task F<NNN>-n per PLAN / CONTRACT, traced to task + AC, tests and lint run, progress and task log updated. Use for "build F012-2", "implement the next task".
argument-hint: 'F<NNN>-n | F<NNN>'
---

# /{{PREFIX}}-build — 03 BUILD (gate)

Runs in `{{CODE_REPO}}` (code changes). Coding rules: `AGENTS.md`, `$AI/rules.md`, `$AI/context/02-team/definition-of-done.md`.

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

## Preconditions (stop if any fails)

- `$FLOW show F<NNN>` → stage `build` (Plan APPROVED). Earlier stage → no code yet; say which skill comes first.
- Task given as `F<NNN>` only → pick the first ⬜ task whose dependencies are ✅, confirm with the user.
- Task row in `progress.md`: owner empty → put the asker's name + 🟡 **before** creating the branch (`TEAM.md` §4); owned by someone else → stop and ask.
- Branch `feature/<area>-F<NNN>-n` from `{{BASE_BRANCH}}` (AGENTS.md "Branch naming"). Uncommitted changes in the tree → ask first.

## Steps

1. Read the task row in `PLAN.md` (ACs, files, depends on), the matching parts of `SPEC.md` / `CONTRACT.md`, facts for the area. Propose a short plan (files to touch, tests to add); high risk → wait for the user's OK.
2. **Implement only this task.** Anything the task / ACs do not ask for = scope creep: stop and ask (`lifecycle.md` §4). A contract that does not work in practice → stop, record the question in `progress.md` §5; do not silently change the interface.
   - **Test first, one AC at a time:** write the test, run it and see it fail for the expected reason, write just enough code, see it pass, next AC. Not practical (styling, configuration, no test setup) → say why and how you verified instead.
   - **Tests worth keeping:** go through the public interface, not internals; take expected values from the SPEC or a worked example, never recomputed the way the code does; a mock returns only what the real service returns.
   - **Library / framework code:** take the version from the lockfile and follow existing usage in the repo. New or unsure API → check the official docs of that version and cite the page; cannot check → say it is unverified.
3. **Trace.** Commit messages (when the user asks you to commit): subject with the change, trailers `Task: F<NNN>-n` and `Refs: AC-…`. No AI attribution trailers. Tests name the AC they cover (`it("AC-2: …")` or a comment).
4. **Verify.** Run lint and the related tests (commands in `AGENTS.md`); report PASS / FAIL / NOT RUN with the reason. Never claim a pass you did not see: quote the command and its result from **after** the last code change. A failure you cannot explain → `debugging.md` in this skill's folder, before any fix.
5. **Record.** Task note in `$AI/tasks/{{TRACK}}/log/F<NNN>-n.md` (done · remaining · blocked; `/{{PREFIX}}-status note`), evidence in the `progress.md` row (PR / commit + what is left), ✅ only when the PR is merged per DoD. Non-obvious findings → `memory/facts.md`.
6. Never push, open PRs or merge unless asked.

## Gate

When every task of the feature is ✅ / ⛔: `$FLOW check F<NNN>`; green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-test F<NNN>`.
