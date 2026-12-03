---
name: {{PREFIX}}-flow
description: Run the {{PROJECT}} feature lifecycle (00 Requirement → 01 Define → 02 Plan → 03 Build → 04 Test → 05 Review → 06 Ship → 07 Learn). Shows the board of every feature and its stage, what one feature still needs to pass its gate, which skill to run next, and records gate results (PASS / WAIVED / APPROVED / REJECTED) only when a named person decides. Use for "where is feature X", "what is next", "which features are blocked", "approve the plan of F012", "move F012 forward", "start a new feature".
argument-hint: [F<NNN> | new "<title>" | approve F<NNN> | reject F<NNN> <reason> | board]
---

# /{{PREFIX}}-flow $ARGUMENTS

Process (read it once per session, it is the only source): `$AI/workflows/lifecycle.md`. Answer in the language the user writes in.

## 0. Locate

- `AI=.ai` (session in `{{CODE_REPO}}`; in a worktree use the main checkout's `.ai`) or `AI=overlay/.ai` (session in `{{WS_NAME}}`). Neither → the workspace is not installed (`SETUP.md`).
- `FLOW="python3 $AI/scripts/flow.py"`. `WS` = workspace root. Before reading or writing feature state, run `$WS/scripts/share.sh --quiet` so you see teammates' latest gates (failure → say the board may be behind).
- Who is asking: `git config user.name` → `$AI/TEAM.md` §2 → name + role. Unknown → ask before recording any gate.

## 1. Modes

| Input | Do |
|---|---|
| (empty) / `board` | `$FLOW board`. Show it, then: stale features (⚠, >5 days without update), hard gates waiting for approval (stage `plan` / `review` / `ship` with green checks — run `$FLOW check` for those), and for the asker's own features the next skill to run |
| `F<NNN>` | `$FLOW show F<NNN>`. Explain in plain words: stage, what is missing for the gate (❌ lines), who must act, the next skill |
| `new "<title>"` | Ask: is it a client request (→ `/{{PREFIX}}-req`, starts at 00) or internal (→ `/{{PREFIX}}-define`, starts at 01)? Then hand over to that skill |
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
