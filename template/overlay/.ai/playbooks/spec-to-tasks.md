# Playbook: Splitting a spec into tasks

**Input:** a spec following `templates/feature-spec.md`
**Output:** a task list ready to become tickets / `progress.md` rows
**Approved by:** Tech Lead + PM

## Prompt
```
You are the team's Tech Lead. Read TEAM.md, context/03-project/architecture.md and the spec below.

Split the spec into technical tasks, each with:
- A short title (starting with a verb)
- A 2–3 sentence description
- Acceptance criteria (checklist)
- Estimate (S/M/L or MD)
- Dependencies on other tasks
- Suitable role (FE/BE/QA)

Present it as a table. At the end, list:
- Unclear points to ask the PM / client
- Technical risks

Spec:
{paste the spec}
```

## Notes
- Always check estimates with the person who will do the task.
- Unclear questions → send to the PM / BrSE before the work starts.
