---
name: {{PREFIX}}-review
description: Stage 05 REVIEW of the {{PROJECT}} lifecycle (HARD gate) — review the feature's full diff against SPEC.md (every AC met?), run an adversarial review and a security check (code-reviewer + security-reviewer agents), give every finding a clear verdict in REVIEW-REPORT.md, and prepare the hard gate for a reviewer who did not write the code. Use for "review F012", "is F012 ready to ship", "security check this feature".
argument-hint: F<NNN> [base..head]
---

# /{{PREFIX}}-review $ARGUMENTS — 05 REVIEW (HARD gate)

Runs in `{{CODE_REPO}}`. Locate `AI`, `FLOW`, `WS` and the asker as in `/{{PREFIX}}-flow` §0. Process: `$AI/workflows/lifecycle.md`. Report only: never edit code in this skill.

## Steps

1. `$FLOW show F<NNN>` — stage `review`. Diff = the feature's merged PRs / commits (from `progress.md` evidence and `log/F<NNN>-*.md`), or the range the user gives. List files with `--stat` first; exclude secret files with pathspecs (`':(exclude).env*'`) and never print their content.
2. **Spec compliance** (you): for every AC, where it is implemented (file:line / PR) → `met | partial | not met`. Also flag code that no AC asks for (scope creep).
3. **Code review**: run the `code-reviewer` agent on the diff, giving it `SPEC.md` + `CONTRACT.md` paths. **Security**: run the `security-reviewer` agent on the same diff (in parallel). Merge their findings, drop duplicates, keep evidence (file:line).
4. **Adversarial pass** (you): try to break it — invalid / hostile input, missing permission, concurrent use, large data, partial failure, rollback; contract vs implementation mismatches. Record what you checked even when nothing was found.
5. **Write `REVIEW-REPORT.md`**: findings `R-1…` with severity `must | should | nit`. Verdicts are decided **with the user / author**, not invented: `Fixed` (with commit), `False positive` (why), `Accepted risk` (who accepts), `Won't fix` (why), `Deferred` (→ task / issue). A `must` passes only as Fixed or False positive.
6. **Must-fix open** → `$FLOW gate F<NNN> --result REJECTED --back-to build --by <asker> --note "R-…"`, add fix tasks in `progress.md`.
7. **Hard gate.** `$FLOW check F<NNN>` green → present the verdict (AC compliance, findings by verdict, security summary). Approval only from a reviewer who did not author the code (`git log` authors of the feature commits); they say "approve" → `$FLOW gate F<NNN> --result APPROVED --by <reviewer> --note "<PRs reviewed>"`. The AI never approves. Next `/{{PREFIX}}-ship F<NNN>`.
