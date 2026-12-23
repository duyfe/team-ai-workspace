---
title: Playbook — PR review with an agent
tags: [playbook, review, pr]
updated: {{TODAY}}
status: active
---
**TL;DR:** Before sending to a reviewer: run the `code-reviewer` agent on the diff; add specialist reviews (security, performance…) when the diff touches those areas. The human reviewer still reads `.ai/governance/ai-code-review-checklist.md`.

# Playbook — PR review

Prompt (a tool without named agents: ask it to follow `.claude/agents/code-reviewer.md` in a new session):
```text
Review the files changed in `git diff <base>...HEAD` (changed files only) with the code-reviewer agent.
If it touches auth, user input, secrets or external scripts → add a security review.
Group the results: ❌ must fix / ⚠️ should fix / 💡 improvement without behaviour change / ❓ needs a decision. Do not edit code.
```

Reviewers also read: `.ai/governance/ai-code-review-checklist.md`.
