---
title: Security policy for AI use
tags: [security, data, ai-tools, secret]
updated: {{TODAY}}
status: active
---
**TL;DR:** Secrets (env, tokens, cloud credentials) never go into AI, logs or documents. AI tools are allowed per the list below, provided the user has read and follows this file, `data-handling.md` and `.ai/governance/ai-usage-policy.md`.

# Security policy for AI use

> This file only summarises what the AI needs to know. The contract / NDA with the client always wins — if they conflict, ask <Tech Lead / PM>.

## Data classification
| Level | Examples in this project | May go into AI? |
|---|---|---|
| Public | Content live on production | Yes |
| Internal | `.ai/` documents, plan, progress | Yes, following the rules below |
| Confidential | `{{CODE_REPO}}` source, documents from the client, dev / staging links | Yes, following the rules below and when the client contract allows it |
| Secret | `.env*`, API tokens, cloud credentials, passwords, personal data (PII) | **Never** |

## Allowed AI tools
- <List of allowed tools, or "any tool, under the conditions below">.
- Condition: before use, the user **must read and follow** this file, `.ai/context/01-org/data-handling.md` and `.ai/governance/ai-usage-policy.md`. Tools that cannot read `.ai/` automatically: the user applies these rules themselves.
- Secret-level data goes into no AI tool, even one that promises not to store data.

## Repo-specific rules
- Never open or print `.env*` and credential files (<list the exact paths>). Scripts that need env vars: run them, do not read them.
- Never write URLs with tokens, cookies or auth headers into `.ai/` or reports.
- Record only the **location** of a secret (e.g. "GitHub Secrets `API_KEY`"), never its value.
- Production deploys, infrastructure changes, data deletion: explicit approval for each action.
