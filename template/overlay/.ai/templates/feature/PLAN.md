---
title: PLAN — [[ID]] [[TITLE]]
tags: [plan, tasks, [[ID]]]
updated: [[DATE]]
---
**TL;DR:** <n tasks, total MD, order, main risk>

# PLAN — [[ID]] [[TITLE]]

## 1. Approach
<Technical approach in 3–8 lines: where in the code (`codebase-map.md`), patterns reused, ADRs touched>

## 2. Tasks
<!-- IDs [[ID]]-1, [[ID]]-2… Every AC of SPEC must appear in at least one row. Copy each task into progress.md §2, group "### [[ID]] — [[TITLE]]". -->
| ID | Task | Role | MD | ACs | Depends on | Files / area |
|---|---|---|---:|---|---|---|
| [[ID]]-1 | <verb + object> | FE | | AC-1 | — | |
| [[ID]]-2 | <…> | BE | | AC-2 | [[ID]]-1 | |

## 3. Test approach
<Which ACs are covered by unit / integration / E2E / manual tests, through which interface, test data>

## 4. Risks & mitigation
| Risk | Mitigation | Owner |
|---|---|---|

## 5. Readiness
<!-- Gate 02 needs every box ticked. -->
- [ ] FE: screens, states and API needs are clear
- [ ] BE: data, endpoints, errors and permissions are clear
- [ ] QA: every AC can be tested and test data is available
- [ ] Estimates agreed by the people doing the tasks

## 6. Release & rollback
<!-- Planned here, confirmed at Ship. A plain revert is enough → replace the lines with "N/A — <reason>". -->
- Release: <all at once / flag / part of the users; deploy order, migrations>
- Go back: <how, how long it takes, what cannot be undone>
- Watch: <signal and threshold that trigger the rollback, who watches, for how long>
