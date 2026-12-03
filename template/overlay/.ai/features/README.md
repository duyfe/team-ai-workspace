# Features — one folder per feature / change request

> Process: `../workflows/lifecycle.md` (8 stages, gates). Create folders only with `python3 .ai/scripts/flow.py new` (or `/{{PREFIX}}-req`, `/{{PREFIX}}-define`) so numbers stay unique — run `scripts/share.sh` first to get teammates' latest numbers.

```
features/F012-login-sso/
├── STATE.md          stage + gate log (written only by flow.py)   ← read this on the remote to know where a feature is
├── REQ-012.md        00 client request, verbatim (optional)
├── SPEC.md           01 spec: scope, AC-1…n, risk, open questions
├── CONTRACT.md       02 API / data / UI states agreed by FE, BE, QA
├── PLAN.md           02 approach, tasks F012-n (also rows in tasks/{{TRACK}}/progress.md), readiness
├── TEST-REPORT.md    04 AC → test → PASS / FAIL / NOT RUN
├── REVIEW-REPORT.md  05 spec compliance, findings + verdicts, security
└── RETRO.md          07 lessons + where they were stored
```

Build status (03) is not a file here: it is the feature's task rows in `progress.md` + `tasks/{{TRACK}}/log/F012-n.md`. Ship (06) writes `../CHANGELOG.md`.

Board: `python3 .ai/scripts/flow.py board` (add `--all` for done / dropped).
