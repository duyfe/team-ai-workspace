# 06 — Command reference

`<ws>` = the `{{WS_NAME}}` folder, `<repo>` = the `{{CODE_REPO}}` folder (default `<ws>/../{{CODE_REPO}}`).

## Commands in your AI tool

Written with `/` as in Claude Code; other tools: [09](09-ai-tools.md).

| Command | Open in | What it does |
|---|---|---|
| `/{{PREFIX}}-status` | repo or workspace | Answers for the asker's role (read-only) |
| `/{{PREFIX}}-status <question>` | repo or workspace | Specific question: "how far is A-6?", "what is waiting for the client?" |
| `/{{PREFIX}}-status update` | repo or workspace | Rewrites `PROJECT-STATUS.md` (full) + `PROJECT-STATUS-SUMMARY.md` (preloaded summary) from plan, progress, logs, reports |
| `/{{PREFIX}}-status report` | repo or workspace | Weekly report (table by person), saved as `.ai/reports/weekly/<year>-W<week>.md`; plus a draft in the client's language on request (not saved) |
| `/{{PREFIX}}-status note <TASK> <text>` | repo or workspace | Adds a status note at the top of `log/<TASK>.md`; `→ <name>:` leaves a reminder for someone |
| `/{{PREFIX}}-report [--dry-run] [--date YYYY-MM-DD]` | repo or workspace | End of day: note per task, `progress.md` (if status changed), `status/<name>.md`, facts, `PROJECT-STATUS.md` + summary, weekly report (Fridays), prints the daily report + pending push commands (never pushes) |
| `/{{PREFIX}}-flow [F<NNN> \| next \| board \| approve \| reject \| waive \| size]` | repo or workspace | Feature board, what blocks a gate, `next` runs stages in a row until a person is needed, records gate results (approvals only from the named person) |
| `/{{PREFIX}}-req` · `-define` · `-plan` | repo or workspace | Stages 00 · 01 · 02 (hard gate): verbatim request, SPEC, CONTRACT + PLAN + task rows |
| `/{{PREFIX}}-build F<NNN>-n` · `-test` · `-review` | repo | Stages 03 · 04 · 05 (hard gate): implement one task, AC → test report, review + security report |
| `/{{PREFIX}}-ship` · `-learn` | repo or workspace | Stages 06 (hard gate) · 07: CHANGELOG + go / no-go, retro + knowledge updates |
| "use the code-reviewer agent to review the diff" | repo | Reviews the diff against `.ai/rules.md` (report only) |
| "use the evidence-checker agent, mode spec, on F012" / "mode finding, on R-1" | repo | Checks each AC against the code / whether a finding is real (report only) |
| "use the security-reviewer agent on the diff" | repo | Security review (report only) |

## Workspace scripts

| Command | Options | What it does |
|---|---|---|
| `<ws>/install.sh [repo]` | `--dry-run`, `--no-hooks` | Links `.ai`, `CLAUDE.md`, `AGENTS.md`; inserts hooks; copies agents / skills. Old files → `<ws>/backups/` |
| `<ws>/scripts/sync.sh [repo]` | — | Copies agents / skills workspace → repo (removes the ones the workspace dropped) |
| `<ws>/scripts/sync.sh --check [repo]` | — | Lists drift, exit 1 if any |
| `<ws>/scripts/sync.sh collect [repo]` | — | Copies agents / skills edited in the repo back to the workspace |
| `<ws>/scripts/share.sh [repo]` | `--quiet` | Registers the merge driver → commits `.ai/` → pull --rebase → push → syncs agents / skills |
| `<ws>/scripts/merge-table-rows.py` | called by git | Row-level merge for `progress.md`, `plan.md` |
| `<ws>/scripts/doctor.sh [repo]` | — | Installation check (read-only) |
| `.ai/scripts/gen-codebase-map.sh <dir> <depth>` | from the code repo root | Writes the directory tree into `knowledge/<code repo>/codebase-map.md` |
| `python3 .ai/scripts/know.py check [--strict]` · `index` · `status [--json]` | repo or workspace | Validate knowledge (ERROR → exit 1) · write the index in `.ai/index/` (not committed) · counts, overdue ADRs, old verifications, index freshness |
| `python3 .ai/scripts/know.py find <words>` · `new doc <component> <scope>` · `new adr "<title>"` | repo or workspace | Search knowledge + ADRs · create a document / ADR from `templates/knowledge/` |
| `python3 .ai/scripts/know.py verify <file> --by NAME --status verified\|partially-verified\|stale` | repo or workspace | Record who checked a document against the code — only after that person says so (`knowledge/README.md` §5) |
| `python3 .ai/scripts/flow.py archive [--keep-days 14] [--dry-run]` · `counts [--json]` | repo or workspace | Move finished task rows + logs to the archive · task counts incl. archived |
| `python3 .ai/scripts/flow.py reopen <TASK> --by NAME --note …` | repo or workspace | Finished task → 🟡 (row + log back from the archive); refused for tasks of a done feature — `lifecycle.md` §5 |
| `python3 .ai/scripts/flow.py new\|board\|show\|check\|gate\|doc\|drop` | repo or workspace (`overlay/.ai/…`) | Feature lifecycle — [08](08-feature-lifecycle.md) |

## Git hooks (in `<repo>/.git/hooks/`)

| Hook | What it does | Blocks git? |
|---|---|---|
| `post-commit` | Appends a row to `log/<TASK>.md`; warns about task ownership | No |
| `pre-push` | Runs `share.sh` in the background, log in `<ws>/.share.log` | No |

## Conventions

Not repeated here — see the source:

| Item | Source |
|---|---|
| Branches, commits (task ID, no AI trailers), PRs | `overlay/.ai/context/02-team/coding-conventions.md` |
| Task status symbols (⬜ 🟡 ✅ ⛔ ❓) | Top of `overlay/.ai/tasks/{{TRACK}}/progress.md` ("How to update") |
| Task note format, `facts.md` line | `overlay/.ai/TEAM.md` §5, skill `{{PREFIX}}-status` §5 |
