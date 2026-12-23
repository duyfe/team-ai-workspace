---
name: {{PREFIX}}-define
description: Stage 01 DEFINE — turn a confirmed request into SPEC.md — scope, testable AC-n (Given/When/Then), risk, open questions — then the Define gate. Use for "write the spec", "acceptance criteria", "define F012".
argument-hint: '[F<NNN> | "<title>" for an internal feature]'
---

# /{{PREFIX}}-define — 01 DEFINE (gate)

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

**Size first** (`lifecycle.md` §6): not a feature at all (bug, chore, migration task, ≤ 0.5 MD, no new behaviour) → stop, it is a normal task in `progress.md`. Otherwise propose `lite` (≤ ~3 MD, low risk, one person, no new FE/BE interface) or `full`, let the user confirm, and set it with `$FLOW size F<NNN> <lite|full> --by <asker> --note …` when it differs. In doubt → `full`.

## Steps

1. **Input.** Existing feature → `$FLOW show F<NNN>`; it must be at stage `define` (at `requirement` → the request is not confirmed yet: stop, point to `/{{PREFIX}}-req`). Internal feature without a client request → `$WS/scripts/share.sh --quiet`, `$FLOW new "<title>" --owner <asker> --size <lite|full>` and set `requirement: none — internal request by <name>`.
2. **Read only what is needed:** `REQ-<NNN>.md`, `$AI/context/03-project/project-brief.md`, `$AI/knowledge/domain.md`, related knowledge and decisions (`python3 $AI/scripts/know.py find <topic>` — state the verification status of what you use), facts by tag. For impact on code: `$AI/knowledge/<component>/codebase-map.md` (session in `{{CODE_REPO}}` may grep the code; in the workspace, say what needs checking in the code).
3. **Write `SPEC.md`** (template already in the folder):
   - Goal, in / out of scope (say explicitly what is **not** done).
   - **AC-1…AC-n**, one behaviour each, Given / When / Then with an observable result (screen text, status code, record saved, email sent). No "works correctly", "fast", "user-friendly" without a number. Cover the error / empty / permission cases the request implies.
   - Every AC traces to the request (cite the REQ sentence) or is marked `[assumption]` — assumptions also go to Open questions.
   - Non-functional, risk `Level: low|medium|high` with reasons (business impact, unknowns, touching hot files / production data). Update `risk:` in `STATE.md` frontmatter to match (the only STATE field you edit by hand).
   - Open questions as `- [ ] question (who answers)`.
4. **Gap scan, then self-check** before the gate. Go through: roles and permissions · data (fields, uniqueness, limits, lifecycle) · screen states (empty, loading, error) · failures of external services · concurrent use · volumes and speed · existing data · wording the client must supply. Unclear and it changes scope, an AC or the risk → an open question; the rest → a stated default. Then: every AC testable by QA without asking you? Scope creep vs the REQ? Conflicts with `domain.md` / ADRs? Fix, then show the user a short summary (AC list + risk + open questions).
5. **Questions.** Look up facts yourself (code, knowledge); ask people only for decisions. At most 5 per round, the ones others depend on first, each with a recommended answer and its reason, so "yes" is enough. A recommendation is not an answer: the box stays unticked until the person replies. Questions go to the person who can answer (client questions → draft for the CTL / PM; internal → `progress.md` §5 Decisions). Answered → tick `- [x] … → answer`; deliberately postponed → `- [x] deferred to <stage>: …`.
**Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): after step 5 continue with `/{{PREFIX}}-plan` steps 2–6 in this session (`PLAN.md` already exists, `CONTRACT.md` optional); the gate below is then ONE **hard** gate (Define+Plan) approved by the Tech Lead — never record it yourself.
6. **Gate.** `$FLOW check F<NNN>`. Green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-plan F<NNN>`. Not green → list what is missing; only a named person may WAIVE (via `/{{PREFIX}}-flow waive`).

Later changes to SPEC: add a row to "Change log"; after Plan approval this is change control (`lifecycle.md` §5).
