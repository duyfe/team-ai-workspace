---
name: {{PREFIX}}-ship
description: Stage 06 SHIP of the {{PROJECT}} lifecycle (HARD gate) — verify every earlier gate passed, summarise the change (CHANGELOG entry, release notes, rollback, client message draft) and hand the go / no-go decision to the CTL / PM. The AI never releases or deploys. Use for "ship F012", "prepare the release", "release notes for F012", "is everything ready to go live".
argument-hint: F<NNN> [F<NNN> …]
---

# /{{PREFIX}}-ship $ARGUMENTS — 06 SHIP (HARD gate)

Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`. Several features in one release → do steps 1–3 per feature, one CHANGELOG entry.

## Steps

1. `$FLOW show F<NNN>` — stage `ship`. Verify gates 01–05 in the gate log (Plan and Review APPROVED); a missing / waived gate is listed explicitly in the summary.
2. **Release readiness** — collect, do not assume: PRs merged into `{{BASE_BRANCH}}`, tests of TEST-REPORT still valid for the merged commit (rerun if the code changed after testing), migrations / config / env changes (names only, never values), deploy order, **rollback path**, monitoring after release, who is on duty.
3. **Summarise** in `$AI/CHANGELOG.md` under `## [Unreleased]` (or the release version the user gives): `### Added / Changed / Fixed`, one user-visible line per change with `[F<NNN>]` and PR numbers. Also draft, in the client's language when asked, a release note / message — marked "draft — review before sending".
4. **Hard gate.** `$FLOW check F<NNN>` green → present go / no-go: what ships, gates, risks, rollback, open items. **A person decides the release** (CTL / PM). They say "approve / go" → `$FLOW gate F<NNN> --result APPROVED --by <name> --note "release <version/date>, deploy by <who>"`. No-go → `REJECTED` with the reason and the stage to return to.
5. Never deploy, tag, merge or push; give the user the exact commands / checklist for the people who do (`engineering:deploy-checklist` style), production needs separate authorization.
6. Next `/{{PREFIX}}-learn F<NNN>` — retro is mandatory, offer a date.
