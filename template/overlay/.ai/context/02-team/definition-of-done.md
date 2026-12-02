---
title: Definition of Done
tags: [process, dod, quality]
updated: {{TODAY}}
status: active
---
**TL;DR:** A task is done = lint + tests pass, follows `.ai/rules.md`, PR reviewed / merged, `progress.md` has evidence, the task log has a final note.

# Definition of Done

## A code task
- [ ] Lint passes (`<command>`; errors in files outside the task are noted as pre-existing)
- [ ] Related tests pass (`<command>`), reported as PASS / FAIL / NOT RUN with the reason
- [ ] Follows `.ai/rules.md`
- [ ] Hot-file entries sent to their owner (if any)
- [ ] PR follows `.ai/templates/pull-request.md` and has been reviewed
- [ ] `progress.md` updated (🟡 + evidence; ✅ when the PR is merged)
- [ ] Final note in `.ai/tasks/{{TRACK}}/log/<TASK>.md` (done / remaining / blocked); new findings → `.ai/memory/facts.md`

## Infrastructure / CI / script work
- [ ] Tried locally or on a dev environment, reported as PASS / FAIL / NOT RUN
- [ ] Reviewed by the owner (CI, infra, deploys are high-risk)
- [ ] A rollback path exists if production is touched
