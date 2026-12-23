---
project: <project-slug>
component: <component> # single-repo ADR; for project-level ADR delete this line and use `affects`
# affects: [frontend, api] # ONLY for cross-repo / project-level ADRs (file lives in projects/<x>/decisions/)
type: incident-fix # incident-fix | architecture | cicd | dependency | security
status: accepted # proposed | accepted | rejected | deprecated | superseded — see shared/vocabulary.yaml [adr_status]
date: YYYY-MM-DD
summary: "" # REQUIRED, 1-2 sentences: problem + chosen option + key reason. Indexed verbatim into index/decisions.md — agents read this instead of the body.
tags: [] # free-form lowercase-kebab, e.g. [trivy, npm-audit, github-actions]
related: [] # other ADRs: bare slug (same folder) or relative path, e.g. [2026-09-14-foo, ../../api/decisions/2026-08-01-bar.md]
# supersedes: [] # ADRs this one replaces — set their status to `superseded`
# superseded_by: <ref> # only when status: superseded
# decision_makers: [] # optional: who decided (e.g. [dev-a, tech-lead]); MADR consulted/informed intentionally not used
prs: [] # optional: PR numbers, e.g. [528, 529] — stable through squash/rebase. NO commit hashes (dropped 2026-09-16, see shared/decisions/)
environments_affected: [] # e.g. [prod]
---

<!-- Lifecycle: keep `status: proposed` while the change is not merged/applied on the target;
     flip to `accepted` (and fill `prs` if a PR exists) once it is. A reversed decision gets a NEW ADR
     (status of the old one -> superseded + superseded_by), do not rewrite history in place. -->

# <Tiêu đề ngắn gọn của quyết định / sự cố>

## Triệu chứng

<!-- What was observed: error, alert, wrong behavior. Include evidence (log excerpt, screenshot ref). -->
<!-- For non-incident ADRs (architecture/cicd/dependency/security) rename to "## Bối cảnh" and describe the context + problem. -->

## Root cause

<!-- The actual cause, not the symptom. When did it start, why did the old flow work before. -->
<!-- Non-incident ADRs may drop this section. -->

## Fix

<!-- What was changed: files, config, infra. Reference the PR via frontmatter `prs` if any; do not list commit hashes. -->
<!-- Non-incident ADRs may rename to "## Quyết định". -->

## Lý do / Trade-off

<!-- Why this solution over alternatives. What was considered and rejected, and why. -->

## Phòng ngừa

<!-- Prevention: tests added, alerts, checklist items, docs updated. How the decision is confirmed (verification run). -->
<!-- If the fix lives in another dev's repo and intentionally deviates from local conventions,
     add a protective note here: "this file is intentionally non-standard — do not refactor". -->
