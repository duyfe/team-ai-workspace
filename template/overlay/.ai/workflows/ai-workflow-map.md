# People + AI workflow map — {{PROJECT}}

> For each step: what the AI does, what people do, who is finally accountable (A). Adjust the tables to the project's real process.

## Features (the 8-stage lifecycle — detail: `lifecycle.md`; `lite` merges 01+02, 04+05, 06+07; bugs / chores / migration tasks are not features, §6)
| Stage | AI does | People do | A | Gate |
|---|---|---|---|---|
| 00 Requirement | Records the request verbatim, lists gaps, drafts questions for the client | Get the original, send questions, confirm with the client | CTL / PM | gate (optional) |
| 01 Define | Drafts SPEC: scope, AC-1…n, risk, open questions | Answer questions, check ACs are what the client wants | CTL / PM | gate |
| 02 Plan | Readiness check as FE / BE / QA, CONTRACT, PLAN, task rows | Agree estimates, **approve** | Tech Lead | **hard** |
| 03 Build | Implements one task at a time, traced to task + AC, runs tests | Review PRs, merge | Dev | gate |
| 04 Test | Maps every AC to a test, runs them, TEST-REPORT | Manual / UAT checks, accept NOT RUN items | QA / Dev | gate |
| 05 Review | Spec compliance, code agent (+ security agent when risky), adversarial pass, REVIEW-REPORT | Decide verdicts, **approve** (not the author) | Reviewer | **hard** |
| 06 Ship | Verifies gates, CHANGELOG, release notes, rollback checklist | **Go / no-go**, deploy, tell the client | CTL / PM | **hard** |
| 07 Learn | Collects numbers, drafts retro, writes lessons into knowledge | Hold the retro, own actions | Feature owner | gate |

## Working on a task
| Step | AI does | People do | A |
|---|---|---|---|
| Claim | Reads plan / progress, points out dependencies, hot files | Put their name in `progress.md`, create the branch | Dev |
| Analyse | Reads the related code, proposes a plan, lists assumptions | Approve the plan (mandatory when high-risk) | Dev |
| Code | Writes code following `.ai/rules.md`, runs lint / tests | Answer business questions | Dev |
| Review | `code-reviewer` agent first pass | Review the logic, approve | Reviewer |
| Record | Task note, facts, `/{{PREFIX}}-report` | Approve the draft, commit, push | Dev |

## Other work
| Work | AI does | People do | A |
|---|---|---|---|
| Task tracking | Hook logs commits into the task log; AI writes end-of-session notes (`/{{PREFIX}}-status note`); answers "how far is task X" | Add task IDs to commits, push code | Dev |
| Status reports | `/{{PREFIX}}-status report`: table by person, flags 🟡 tasks without updates | Read, send to the client (review translations) | CTL |
| Monthly planning | Reads plan + progress, proposes an order | Choose, adjust MD | Lead / CTL |
| CI / infrastructure | Drafts changes, runs them locally | Review, decide, deploy | Infra owner |
| Incidents | Analyses logs (secrets removed), suggests causes | Handle it, talk to the client | Tech Lead |

## Not delegated to AI
- Approving hard gates (Plan, Review, Ship) or waiving soft gates; confirming a client request.
- Deciding scope, priorities, final estimates; official client communication (AI only drafts).
- Approving PRs, merging, deploying, changing the client repo's configuration.
- Reading / printing secrets.
