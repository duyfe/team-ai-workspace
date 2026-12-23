---
name: {{PREFIX}}-flow
description: For {{PROJECT}} feature lifecycle — board, what blocks a gate, `next` runs the stages in a row and stops only for a person; records PASS / WAIVED / APPROVED / REJECTED only when a named person decides; feature size lite / full. Use for "where is F012", "approve the plan", "what's next".
argument-hint: '[F<NNN> | next F<NNN> | new "<title>" | approve F<NNN> | reject F<NNN> <reason> | size F<NNN> lite|full | board]'
---

# /{{PREFIX}}-flow

Process source: `$AI/workflows/lifecycle.md` — open only the section you need (§2 gates and approvers, §5 change control); `$FLOW check` already applies §3. Answer in the language the user writes in.

## 0. Locate

- `AI=.ai` (session in `{{CODE_REPO}}`; in a worktree use the main checkout's `.ai`) or `AI=overlay/.ai` (session in `{{WS_NAME}}`). Neither → the workspace is not installed (`SETUP.md`).
- `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"`. `WS` = workspace root (`realpath $AI/../..`). Before reading or writing feature state, run `$WS/scripts/share.sh --quiet` so you see teammates' latest gates (failure → say the board may be behind).
- Who is asking: `git config user.name` → `$AI/TEAM.md` §2 → name + role. Unknown → ask before recording any gate.

## 1. Modes

| Input | Do |
|---|---|
| (empty) / `board` | `$FLOW board`. Show it, then: stale features (⚠, >5 days without update), hard gates waiting for approval (stage `plan` / `review` / `ship` with green checks — run `$FLOW check` for those), and for the asker's own features the next skill to run |
| `F<NNN>` | `$FLOW show F<NNN>`. Explain in plain words: stage, what is missing for the gate (❌ lines), who must act, the next skill |
| `next F<NNN>` | §4 — run the stages in a row, stop only where a person is needed |
| `size F<NNN> lite\|full` | Before Build only: `$FLOW size F<NNN> <size> --by <asker> --note "<why>"` (criteria `lifecycle.md` §6) |
| `new "<title>"` | First: is it a feature at all? Bug / chore / migration task ≤ 0.5 MD → a normal task, no feature (`lifecycle.md` §6). Otherwise ask: is it a client request (→ `/{{PREFIX}}-req`, starts at 00) or internal (→ `/{{PREFIX}}-define`, starts at 01)? Then hand over to that skill |
| `approve F<NNN>` | §2 |
| `reject F<NNN> <reason>` | `$FLOW gate F<NNN> --result REJECTED --by <asker> --note "<reason>" [--back-to <stage>]` — ask which stage to go back to when unclear (`lifecycle.md` §5) |
| `waive F<NNN> <reason>` | Soft gates only, §2 rules |
| plain question | Answer from `$FLOW board --json` / `show`, cite the files |

## 2. Recording a gate (the only way the stage moves)

1. `$FLOW check F<NNN>` and show the result.
2. Soft gate, all green → `$FLOW gate F<NNN> --result PASS --by <asker>`.
3. Hard gate (Plan, Review, Ship) → ask the asker to confirm with an explicit "approve" and check their role fits (`lifecycle.md` §2.3: Plan → Tech Lead; Review → not the author of the code — check `git log` authors of the feature's task branches; Ship → CTL / PM). Then `--result APPROVED --by <asker> --note "<what was reviewed, link>"`.
4. Soft gate not green and the asker accepts the gaps → `--result WAIVED --by <asker> --note "<gap + reason>"`.
5. **Never** record APPROVED / WAIVED for someone who did not say so in this conversation, and never with `--by AI`. Someone approved elsewhere (PR comment, chat) → ask the user to paste / link it and put the link in `--note`.
6. After recording: say the next stage + skill, and that the gate reaches teammates with `$WS/scripts/share.sh` (or the next code push).

## 3. Rules

- Never edit `stage:` or the gate log in `STATE.md` by hand; never edit another person's documents beyond what the stage skill asks.
- Feature tasks are rows of `$AI/tasks/{{TRACK}}/progress.md` (group `### F<NNN> — …`); their status follows `TEAM.md` §4.
- Each stage's documents are created from `$AI/templates/feature/` when the feature enters the stage; missing → `$FLOW doc F<NNN> <PLAN|CONTRACT|TEST-REPORT|REVIEW-REPORT|RETRO|REQ>` (never overwrites).

## 4. Mode: next (run the lifecycle with as few stops as possible)

Loop:
1. `$FLOW next F<NNN> --json` → `action`:
   - `work` → run the stage skill in `skill` (follow it fully, including the `lite` notes); then loop.
   - `record_pass` → `$FLOW gate F<NNN> --result PASS --by <asker>` (the asker runs this session; soft gate only); then loop.
   - `await_approval` → **stop**: show the summary for the approver named in `approver`; record APPROVED only if that person says so here (§2).
   - `none` → stop, the feature is closed.
2. Also stop when: a question needs an answer from a person or the client, a readiness box / estimate needs someone else, the stage is `build` and the next task is owned by someone else, a test cannot run (`NOT RUN`), or the user says stop. Say why you stopped and what unblocks it.
3. In `build`, implement one task per loop and stop before committing (commits only when the user asks).
