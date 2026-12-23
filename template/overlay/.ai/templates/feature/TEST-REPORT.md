---
title: TEST REPORT — [[ID]] [[TITLE]]
tags: [test, qa, [[ID]]]
updated: [[DATE]]
---
**TL;DR:** <x / n AC PASS · environment · build / commit tested>

# TEST REPORT — [[ID]] [[TITLE]]

- **Tested:** <branch / commit / build> on <environment> · **By:** <name> (+ AI) · **Date:** <YYYY-MM-DD>

## 1. AC coverage
<!-- One row per AC of SPEC (none missing). Result: PASS | FAIL | NOT RUN. Evidence = test file + name, command output summary, screenshot path. Never invent output. A PASS with empty evidence blocks the gate. -->
| AC | Test (type · file / case) | Result | Evidence |
|---|---|---|---|
| AC-1 | <unit · path/to/test.spec.ts "…"> | NOT RUN | |

## 2. Other checks
| Check | Command | Result |
|---|---|---|
| Lint | `<command>` | NOT RUN |
| Full test suite | `<command>` | NOT RUN |

## 3. Defects found
| # | Description | Severity | Task / fix |
|---|---|---|---|
