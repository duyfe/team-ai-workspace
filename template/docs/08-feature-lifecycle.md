# 08 — Feature lifecycle (00 Requirement → 07 Learn)

The AI runs every feature / change request through 8 stages. Each stage produces one document and ends at a gate, so anyone can see where a feature is and why it is (not) moving. The rules live in one file: `overlay/.ai/workflows/lifecycle.md` — this page is the human guide.

```mermaid
flowchart LR
  R["00 REQUIREMENT<br/>REQ-NNN.md<br/><i>gate · optional</i>"] --> D["01 DEFINE<br/>SPEC.md<br/><i>gate</i>"]
  D --> P["02 PLAN<br/>CONTRACT.md · PLAN.md<br/><b>HARD GATE</b>"]
  P --> B["03 BUILD<br/>tasks in progress.md<br/><i>gate</i>"]
  B --> T["04 TEST<br/>TEST-REPORT.md<br/><i>gate</i>"]
  T --> V["05 REVIEW<br/>REVIEW-REPORT.md<br/><b>HARD GATE</b>"]
  V --> S["06 SHIP<br/>CHANGELOG<br/><b>HARD GATE</b>"]
  S --> L["07 LEARN<br/>RETRO.md · knowledge<br/><i>gate</i>"]
  T -. FAIL .-> B
  V -. must-fix .-> B
  P -. spec unclear / CR .-> D
```

## Not everything is a feature — pick the size

| Size | Typical work | What you do | Approvals |
|---|---|---|---|
| **0 — task** | Bug, chore, refactor, migration task, ≤ 0.5 MD, no new behaviour | As before: row in `progress.md`, branch, PR | PR review |
| **1 — `lite`** | Small feature ≤ ~3 MD, low risk, one person | 4 touches: Define+Plan → Build → Test+Review → Ship+Retro | Tech Lead (plan), CTL / PM (ship) |
| **2 — `full`** | Client request with acceptance, medium / high risk, several people, new interface | All 8 stages | Tech Lead, reviewer, CTL / PM |

`/{{PREFIX}}-flow next F012` runs the stages one after another and stops only when a person is needed (a question, an approval, a task owned by someone else). Rules and limits: `lifecycle.md` §6.

## Gates in one minute

| | Gate (soft) | Hard gate (Plan, Review, Ship) |
|---|---|---|
| Who checks | `flow.py check` (automatic) + the stage owner | `flow.py check` + a named approver |
| Passes with | `PASS` when all green, or `WAIVED` by a person with a reason | `APPROVED` by a named person, checks must be green — no waiver |
| Can the AI pass it? | It can record `PASS` for you when green | **Never.** Only after the approver says "approve" |
| Approver | — | Plan: Tech Lead · Review: a reviewer who did not write the code · Ship: CTL / PM |

## Who runs what

| Role | Typical commands | Where |
|---|---|---|
| CTL / PM | `/{{PREFIX}}-req` (client request), `/{{PREFIX}}-define`, `/{{PREFIX}}-flow approve F012` (Ship), `/{{PREFIX}}-ship`, `/{{PREFIX}}-flow` board | workspace or code repo |
| Tech Lead | `/{{PREFIX}}-plan`, `/{{PREFIX}}-flow approve F012` (Plan), `/{{PREFIX}}-review` | code repo |
| Dev | `/{{PREFIX}}-build F012-2`, `/{{PREFIX}}-test`, `/{{PREFIX}}-status note` | code repo |
| QA | `/{{PREFIX}}-test F012`, `/{{PREFIX}}-flow waive …` for NOT RUN items | code repo |
| Everyone | `/{{PREFIX}}-flow` (board), `/{{PREFIX}}-flow F012` (what is missing), `/{{PREFIX}}-learn` | anywhere |

## Example: a client request end to end

1. Client email arrives → CTL: `/{{PREFIX}}-req "SSO login"` + paste the email. AI creates `features/F012-sso-login/REQ-012.md`, lists 3 unclear points and drafts the reply. Client answers → `Client confirmed: yes` → gate PASS.
2. `/{{PREFIX}}-define F012` → `SPEC.md` with AC-1…AC-6, risk medium → gate PASS.
3. Tech Lead: `/{{PREFIX}}-plan F012` → CONTRACT, PLAN with tasks F012-1…4 (also in `progress.md`), readiness ticked after asking FE / BE / QA → Tech Lead says "approve" → **APPROVED**.
4. Devs claim F012-1…4 in `progress.md`, `/{{PREFIX}}-build F012-1` on `feature/auth-F012-1`; commits carry `Task: F012-1`, `Refs: AC-1`. The AI writes a failing test per AC first, then the code. All ✅ → gate PASS.
5. `/{{PREFIX}}-test F012` → every AC has a test with evidence (a `PASS` without evidence is refused); AC-4 FAIL → REJECTED back to build, fix task F012-5, re-test → PASS.
6. `/{{PREFIX}}-review F012` → evidence-checker (each AC against the code, in a fresh context) and code-reviewer (+ security-reviewer when the risk or the touched area calls for it); every `must` finding is checked again before you see it; findings with verdicts → reviewer (not the author) approves → **APPROVED**.
7. `/{{PREFIX}}-ship F012` → CHANGELOG, release notes, rollback → CTL says "go" → **APPROVED**; people deploy.
8. `/{{PREFIX}}-learn F012` → RETRO, lessons written into `domain.md`, `facts.md`, `rules.md` → stage `done`.

## Seeing where things are

| Without AI (workspace remote) | With AI |
|---|---|
| `overlay/.ai/features/F012-*/STATE.md` — stage + gate log with dates and names | `/{{PREFIX}}-flow` — board, waiting approvals, stale features |
| `overlay/.ai/reports/weekly/<week>.md` — "Features" section | `/{{PREFIX}}-flow F012` — what blocks the gate, who acts next |
| `overlay/.ai/CHANGELOG.md` — what shipped | `/{{PREFIX}}-status` — `PROJECT-STATUS.md` §1b, summary line "Features" |

Feature state reaches teammates like everything else in `.ai/`: on the next code push (pre-push hook) or `scripts/share.sh`. Run `share.sh` before creating a feature so numbers do not clash.

## Script reference (`python3 .ai/scripts/flow.py …`)

| Command | What it does |
|---|---|
| `new "<title>" [--owner NAME] [--req] [--size lite\|full]` | New folder `F<NNN>-<slug>/` with STATE + SPEC (+ REQ with `--req`, starting at stage 00; + PLAN for `lite`) |
| `next F012 [--json]` | What to do now: `work` (which skill), `record_pass`, `await_approval` (who), `none` |
| `size F012 lite\|full --by NAME --note …` | Change the size before Build |
| `board [--all] [--json]` | Every open feature: stage → gate, owner, risk, tasks ✅/total, updated, ⚠ stale (> 5 days) |
| `show F012` | Stage, gate log, tasks, checks of the current gate, next skill |
| `check F012 [--stage S]` | Automatic gate checks; exit 1 when one fails |
| `gate F012 --result PASS\|WAIVED\|APPROVED\|REJECTED --by NAME [--note …] [--back-to S]` | Records the gate (re-runs the checks), moves the stage, creates the next stage's documents |
| `doc F012 PLAN` | Creates a missing document from the template (never overwrites) |
| `drop F012 --by NAME --note …` | Stops a feature |

`--by` must be a name from `TEAM.md` §2; `--by AI` is refused.
