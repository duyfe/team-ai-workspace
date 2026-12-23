---
name: {{PREFIX}}-review
description: Stage 05 REVIEW (hard gate) — spec compliance per AC, code review, adversarial pass, security check, every finding with a verdict in REVIEW-REPORT.md. Use for "review F012", "security check", "ready to ship?".
argument-hint: 'F<NNN> [base..head]'
---

# /{{PREFIX}}-review — 05 REVIEW (HARD gate)

Runs in `{{CODE_REPO}}`. Report only: never edit code in this skill.

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

**Agents:** the instructions of each agent named below are in `.claude/agents/<name>.md`. Your tool cannot start an agent by that name → start a sub-agent, or a new session, with that file as its instructions and only the inputs listed here. Neither is possible → follow the file yourself as a separate pass and write "not independent" in the report's TL;DR, so the reviewer looks harder.

> **Size `lite`** (`STATE.md` `size: lite`, `lifecycle.md` §6): no separate Review stage or approval — steps 1–5 run inside `/{{PREFIX}}-test`.

## Steps

1. `$FLOW show F<NNN>` — stage `review`. Diff = the feature's merged PRs / commits (from `progress.md` evidence and `log/F<NNN>-*.md`), or the range the user gives. List files with `--stat` first; exclude secret files with pathspecs (`':(exclude).env*'`) and never print their content.
2. **Spec compliance**: run the `evidence-checker` agent, mode `spec`, with the paths of `SPEC.md` + `CONTRACT.md` and the file list. It has not seen how the code was written, so give it no summary or opinion. Copy its verdicts and file:line into the report (`met | partial | not met`; `unclear` → not met until the SPEC is clarified); disagree → show both to the user. Code no AC asks for = scope creep.
3. **Code review** (in parallel with step 2): run the `code-reviewer` agent with the file list from step 1 and the paths of `SPEC.md` + `CONTRACT.md` (it reads only the changed files it needs, not the whole diff at once).
   **Security**: run the `security-reviewer` agent (strongest model you can choose, expensive) in parallel **only when** any of these holds — SPEC risk is `medium` / `high`; the diff touches authentication / authorization, sessions / tokens, personal or payment data, file upload, raw SQL / shell / templates, infrastructure / CI / deploy files, or adds / upgrades a dependency; or the user asks for it. Otherwise do the "Security" section yourself with the checklist in `.claude/agents/security-reviewer.md` §Check and write in REVIEW-REPORT §4 which trigger was absent ("security-reviewer not run: low risk, no sensitive area"). Merge findings, drop duplicates, keep evidence (file:line).
   **Verify every `must`** before showing it: one `evidence-checker` run, mode `finding`, with all of them (no `must` → skip). `confirmed` → stays `must`; `refuted` → propose `False positive` with its evidence in Note; `unproven` → keep it and say what is missing.
4. **Adversarial pass** (you): try to break it — invalid / hostile input, missing permission, concurrent use, large data, partial failure, rollback; contract vs implementation mismatches. Record what you checked even when nothing was found.
5. **Write `REVIEW-REPORT.md`**: findings `R-1…` with severity `must | should | nit`. Verdicts are decided **with the user / author**, not invented: `Fixed` (with commit), `False positive` (why), `Accepted risk` (who accepts), `Won't fix` (why), `Deferred` (→ task / issue). A `must` passes only as Fixed (commit in Note) or False positive (reason in Note).
6. **Must-fix open** → `$FLOW gate F<NNN> --result REJECTED --back-to build --by <asker> --note "R-…"`, add fix tasks in `progress.md`.
7. **Hard gate.** `$FLOW check F<NNN>` green → present the verdict (AC compliance, findings by verdict, security summary). Approval only from a reviewer who did not author the code (`git log` authors of the feature commits); they say "approve" → `$FLOW gate F<NNN> --result APPROVED --by <reviewer> --note "<PRs reviewed>"`. The AI never approves. Next `/{{PREFIX}}-ship F<NNN>`.
