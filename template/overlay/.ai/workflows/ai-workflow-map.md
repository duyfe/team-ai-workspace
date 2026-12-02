# People + AI workflow map — {{PROJECT}}

> For each step: what the AI does, what people do, who is finally accountable (A). Adjust the tables to the project's real process.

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
- Deciding scope, priorities, final estimates; official client communication (AI only drafts).
- Approving PRs, merging, deploying, changing the client repo's configuration.
- Reading / printing secrets.
