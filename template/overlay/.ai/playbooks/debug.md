# Playbook: Debugging

## Prompt
```
Read context/03-project/architecture.md.
I have the error below. Please:
1. Summarise the symptom
2. Give 3 hypotheses for the cause, ranked by likelihood
3. For each hypothesis: the fastest way to verify it
Do not propose a fix until the cause is confirmed.

Symptom: {description}
Steps to reproduce: {steps}
Log / stack trace (sensitive data removed): {log}
Recent changes: {latest commit/deploy}
```
