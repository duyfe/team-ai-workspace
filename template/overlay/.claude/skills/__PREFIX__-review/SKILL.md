---
name: {{PREFIX}}-review
description: Stage 05 REVIEW (hard gate) — spec compliance per AC, code review, adversarial pass, security check, every finding with a verdict in REVIEW-REPORT.md. Use for "review F012", "security check", "ready to ship?".
argument-hint: 'F<NNN> [base..head]'
---

# /{{PREFIX}}-review $ARGUMENTS — 05 REVIEW (HARD gate)

Runs in `{{CODE_REPO}}`. Report only: never edit code in this skill.

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

> **Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): no separate Review stage or approval — steps 1–5 run inside `/{{PREFIX}}-test`.

## Steps

1. `$FLOW show F<NNN>` — stage `review`. Diff = the feature's merged PRs / commits (from `progress.md` evidence and `log/F<NNN>-*.md`), or the range the user gives. List files with `--stat` first; exclude secret files with pathspecs (`':(exclude).env*'`) and never print their content.
2. **Spec compliance** (you): for every AC, where it is implemented (file:line / PR) → `met | partial | not met`. Also flag code that no AC asks for (scope creep).
3. **Code review**: run the `code-reviewer` agent with the file list from step 1 and the paths of `SPEC.md` + `CONTRACT.md` (it reads only the changed files it needs, not the whole diff at once).
   **Security**: run the `security-reviewer` agent (Opus, expensive) in parallel **only when** any of these holds — SPEC risk is `medium` / `high`; the diff touches authentication / authorization, sessions / tokens, personal or payment data, file upload, raw SQL / shell / templates, infrastructure / CI / deploy files, or adds / upgrades a dependency; or the user asks for it. Otherwise do the "Security" section yourself with the checklist in `.claude/agents/security-reviewer.md` §Check and write in REVIEW-REPORT §4 which trigger was absent ("security-reviewer not run: low risk, no sensitive area"). Merge findings, drop duplicates, keep evidence (file:line).
4. **Adversarial pass** (you): try to break it — invalid / hostile input, missing permission, concurrent use, large data, partial failure, rollback; contract vs implementation mismatches. Record what you checked even when nothing was found.
5. **Write `REVIEW-REPORT.md`**: findings `R-1…` with severity `must | should | nit`. Verdicts are decided **with the user / author**, not invented: `Fixed` (with commit), `False positive` (why), `Accepted risk` (who accepts), `Won't fix` (why), `Deferred` (→ task / issue). A `must` passes only as Fixed or False positive.
6. **Must-fix open** → `$FLOW gate F<NNN> --result REJECTED --back-to build --by <asker> --note "R-…"`, add fix tasks in `progress.md`.
7. **Hard gate.** `$FLOW check F<NNN>` green → present the verdict (AC compliance, findings by verdict, security summary). Approval only from a reviewer who did not author the code (`git log` authors of the feature commits); they say "approve" → `$FLOW gate F<NNN> --result APPROVED --by <reviewer> --note "<PRs reviewed>"`. The AI never approves. Next `/{{PREFIX}}-ship F<NNN>`.
