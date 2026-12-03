---
name: {{PREFIX}}-define
description: Stage 01 DEFINE of the {{PROJECT}} lifecycle — turn a confirmed request (or an internal idea) into SPEC.md with scope, numbered testable acceptance criteria (AC-n, Given/When/Then), non-functional needs, risk rating and open questions, then run the Define gate. Use for "write the spec", "define F012", "turn this request into a spec", "acceptance criteria for …".
argument-hint: [F<NNN> | "<title>" for an internal feature]
---

# /{{PREFIX}}-define $ARGUMENTS — 01 DEFINE (gate)

Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`. Answer in the user's language.

## Steps

1. **Input.** Existing feature → `$FLOW show F<NNN>`; it must be at stage `define` (at `requirement` → the request is not confirmed yet: stop, point to `/{{PREFIX}}-req`). Internal feature without a client request → `$WS/scripts/share.sh --quiet`, `$FLOW new "<title>" --owner <asker>` and set `requirement: none — internal request by <name>`.
2. **Read only what is needed:** `REQ-<NNN>.md`, `$AI/context/03-project/{project-brief,domain}.md`, related decisions (`grep -l <topic> $AI/decisions/*`), facts by tag. For impact on code: `codebase-map.md` (session in `{{CODE_REPO}}` may grep the code; in the workspace, say what needs checking in the code).
3. **Write `SPEC.md`** (template already in the folder):
   - Goal, in / out of scope (say explicitly what is **not** done).
   - **AC-1…AC-n**, one behaviour each, Given / When / Then with an observable result (screen text, status code, record saved, email sent). No "works correctly", "fast", "user-friendly" without a number. Cover the error / empty / permission cases the request implies.
   - Every AC traces to the request (cite the REQ sentence) or is marked `[assumption]` — assumptions also go to Open questions.
   - Non-functional, risk `Level: low|medium|high` with reasons (business impact, unknowns, touching hot files / production data). Update `risk:` in `STATE.md` frontmatter to match (the only STATE field you edit by hand).
   - Open questions as `- [ ] question (who answers)`.
4. **Self-check** before the gate: every AC testable by QA without asking you? Scope creep vs the REQ? Conflicts with `domain.md` / ADRs? Fix, then show the user a short summary (AC list + risk + open questions).
5. **Questions** go to the person who can answer (client questions → draft for the CTL / PM; internal → `progress.md` §5 Decisions). Answered → tick `- [x] … → answer`; deliberately postponed → `- [x] deferred to <stage>: …`.
6. **Gate.** `$FLOW check F<NNN>`. Green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-plan F<NNN>`. Not green → list what is missing; only a named person may WAIVE (via `/{{PREFIX}}-flow waive`).

Later changes to SPEC: add a row to "Change log"; after Plan approval this is change control (`lifecycle.md` §5).
