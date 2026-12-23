---
name: {{PREFIX}}-ship
description: Stage 06 SHIP (hard gate) — verify all gates, CHANGELOG entry, release notes, rollback checklist, go / no-go for the CTL / PM — never deploys. Use for "ship F012", "prepare the release", "release notes".
argument-hint: 'F<NNN> [F<NNN> …]'
---

# /{{PREFIX}}-ship — 06 SHIP (HARD gate)

Several features in one release → do steps 1–3 per feature, one CHANGELOG entry.

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

## Steps

1. `$FLOW show F<NNN>` — stage `ship`. Verify gates 01–05 in the gate log (Plan and Review APPROVED); a missing / waived gate is listed explicitly in the summary.
2. **Release readiness** — collect, do not assume: PRs merged into `{{BASE_BRANCH}}`, tests of TEST-REPORT still valid for the merged commit (rerun if the code changed after testing), migrations / config / env changes (names only, never values), deploy order, who is on duty. **Rollback and watch** (PLAN §6, update it to what will really happen): how to go back and how long it takes, what cannot be undone (migrations, sent emails), which signal and threshold trigger it, who watches it and for how long. Risk `medium` / `high` → propose a gradual release (flag, part of the users) when the project has the means. A number nobody has given → ask; never invent a threshold.
3. **Summarise** in `$AI/CHANGELOG.md` under `## [Unreleased]` (or the release version the user gives): `### Added / Changed / Fixed`, one user-visible line per change with `[F<NNN>]` and PR numbers. Also draft, in the client's language when asked, a release note / message — marked "draft — review before sending".
**Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): the gate log has only Define+Plan (APPROVED), Build, Test+Review; before step 4 also write a short `RETRO.md` (`/{{PREFIX}}-learn` steps 2–4: numbers, 1–3 lessons, knowledge updates). The hard gate below then closes the feature (`done`).
4. **Hard gate.** `$FLOW check F<NNN>` green → present go / no-go: what ships, gates, risks, rollback, open items. **A person decides the release** (CTL / PM). They say "approve / go" → `$FLOW gate F<NNN> --result APPROVED --by <name> --note "release <version/date>, deploy by <who>"`. No-go → `REJECTED` with the reason and the stage to return to.
5. Never deploy, tag, merge or push; give the user the exact commands / checklist for the people who do (`engineering:deploy-checklist` style), production needs separate authorization.
6. Next `/{{PREFIX}}-learn F<NNN>` — retro is mandatory, offer a date.
