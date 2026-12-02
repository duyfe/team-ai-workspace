---
title: Handling data when working with AI
tags: [security, data, privacy, log]
updated: {{TODAY}}
status: active
---
**TL;DR:** Remove secrets and personal data before pasting logs; use fake data in examples; when in doubt, ask first.

# Handling data when working with AI

- Build / CI logs: remove lines with tokens, URLs with auth query strings, `Authorization` headers and cookies before pasting.
- Real user data (forms, databases, support tickets): never paste it; use fake data.
- Screenshots of dev / staging environments: do not share outside the team.
- Reports in `tasks/*/runs/` and `reports/` contain only public URLs and results — keep it that way.
- Commands that can print secrets (`git diff` of env files, `printenv`, secret managers): print only key names / lengths / hashes, never values.
- A secret leaked into AI / logs / commits: tell <Tech Lead> immediately, rotate the secret, record it (see `.ai/governance/ai-usage-policy.md`).
