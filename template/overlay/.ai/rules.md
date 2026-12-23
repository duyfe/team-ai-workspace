---
title: Coding rules for the AI
tags: [code, rules, convention]
updated: {{TODAY}}
status: draft
---
**TL;DR:** <1–2 sentences: framework, mandatory patterns, prohibitions>. Agents writing / reviewing code must read this file first.

# Coding rules — {{CODE_REPO}}

> Write rules as **do / don't** with a short example; the AI follows that better than long prose. Each rule lives only here (AGENTS.md only summarises 5–10 lines).
> New rules found while working → `memory/facts.md` first, move them here once stable.

## 1. General
- Comments in source code: English.
- No hard-coded secrets / environment URLs; use environment variables / config.
- Follow existing patterns in the repo; do not add libraries on your own (needs the Tech Lead's approval — `knowledge/{{CODE_REPO}}/tech-stack.md`).

## 2. <Language / framework>
| Do | Don't |
|---|---|
| | |

## 3. Structure & naming
-

## 4. Style / CSS (if any)
-

## 5. Tests & lint
- Lint / test commands to run before reporting done: `<command>`.

## 6. Conversion table (for migrations / large refactors)
| Old | New | Notes |
|---|---|---|
| | | |
