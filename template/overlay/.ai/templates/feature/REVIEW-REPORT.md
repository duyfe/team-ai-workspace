---
title: REVIEW REPORT — [[ID]] [[TITLE]]
tags: [review, security, [[ID]]]
updated: [[DATE]]
---
**TL;DR:** <verdict: ready / not ready · open findings · security result>

# REVIEW REPORT — [[ID]] [[TITLE]]

- **Diff:** <base>...<head> (<n> files) · **Reviewer:** <name, not the author> (+ AI) · **Date:** <YYYY-MM-DD>

## 1. Spec compliance
<!-- Every AC of SPEC: met | partial | not met, with where it is implemented (required for "met"). -->
| AC | Status | Where (file:line / PR) |
|---|---|---|
| AC-1 | <met> | |

## 2. Findings
<!-- Severity: must | should | nit. Verdict: Fixed | False positive | Accepted risk | Won't fix | Deferred (→ task / issue). A "must" only passes as Fixed or False positive, with the commit / reason in Note. -->
| ID | Severity | Finding (file:line — problem — why) | Verdict | Note |
|---|---|---|---|---|

## 3. Adversarial review
<What could break it: invalid input, concurrency, permissions, large data, network failure, rollback. What was checked, what was found.>

## 4. Security
<Secrets, input validation / injection / XSS, authn / authz, sensitive data in logs / URLs, dependencies added. "No issue" must say what was checked.>
