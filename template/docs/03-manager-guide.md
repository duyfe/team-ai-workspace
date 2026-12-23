# 03 — Manager / CTL / PM guide

Two ways to know the status, no code reading needed:

| Way | When | Needs |
|---|---|---|
| **Ask the AI** (`/{{PREFIX}}-status`) | You want a summary, a weekly report, a draft for the client | Claude Code (desktop app) or another AI tool ([09](09-ai-tools.md)) + the `{{WS_NAME}}` folder |
| **Read files on the remote** | **Weekly reports** (`overlay/.ai/reports/weekly/`, newest at the end of the list); task table (`overlay/.ai/tasks/{{TRACK}}/progress.md`), plan (`plan.md`), task timelines (`log/<TASK>.md`) | Read access to the workspace repo |

## One-time setup (~5 minutes)

1. Get the workspace: `git clone {{WS_REMOTE}} {{WS_NAME}}`.
2. Open the `{{WS_NAME}}` folder in your AI tool. Claude desktop app: **Code** tab → choose the folder.
3. Type `/{{PREFIX}}-status`. No code repo needed.

## Asking the AI

Type `/{{PREFIX}}-status` and ask in plain words. Examples:

| You ask | The AI answers from |
|---|---|
| "Are we on track this month?" | Month milestone in the plan, tasks done / left, MD used / planned |
| "How far is A-6?" | Status, what is done, what is left, blockers, last commit (date, who) |
| "What did Binh do this week?" | Binh's commits and notes of the last 7 days |
| "What needs a client decision?" | "Decisions needed" (progress §5, open ADRs, blockers in status notes) |
| "What is the biggest risk now?" | Risk table + signals (MD overrun, 🟡 tasks without updates) |
| "How many MD are left?" | Planned / actual MD tables in `plan.md` |

Every answer ends with **Sources** (files + their update date). If data is stale, the AI says so and suggests `/{{PREFIX}}-status update`.

### Weekly report

```
/{{PREFIX}}-status report
```

Gives: overall status (🟢 / 🟡 / 🔴), a table by person, MD, client decisions needed, risks. 🟡 tasks without a commit or note for more than 5 working days are flagged "no update". The AI saves it as `overlay/.ai/reports/weekly/<year>-W<week>.md`; devs also generate it when they run `/{{PREFIX}}-report` on Fridays, so usually you just open the file on the remote.

To send to the client: "add a version in <language>" → the AI drafts it, marked "draft — review before sending".

### Refreshing the picture

```
/{{PREFIX}}-status update
```
The AI re-reads plan, progress, logs and reports, rewrites `PROJECT-STATUS.md` (full) and `PROJECT-STATUS-SUMMARY.md` (summary, preloaded in every session), then says in 3–5 lines what changed. Run it at the start of the week before reporting. Neither file goes to the remote (each machine generates its own).

## Asking / assigning devs

Message the dev directly. To keep it on record: `/{{PREFIX}}-status note <TASK> → <name>: …` (they see it at the top of their `/{{PREFIX}}-status` answers until they reply) or ask the dev to record it in `progress.md` §5 — the AI only knows what is written in the workspace.

## Suggested routine

| When | What |
|---|---|
| Monday | Open last week's report on the remote; need a newer one → `/{{PREFIX}}-status update` → `/{{PREFIX}}-status report` |
| Client asks | Ask `/{{PREFIX}}-status` directly |
| Month end | Ask "actual MD this month vs plan?" and remind devs to fill the table at the end of `plan.md` |
| Client decides something | Record it in `progress.md` §5 "Decided" (the AI drops it from the waiting list) |

## Limits

- The AI only knows what is written: no commits / notes → it reports "no update", it does not guess.
- Without a workspace remote (zip mode) you only see data up to the copy you received.
