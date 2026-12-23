---
name: {{PREFIX}}-req
description: Stage 00 REQUIREMENT — record a client request verbatim as REQ-<NNN>.md, list questions for the client, pass only once the client confirms. Use for "new request from the client", "record this requirement".
argument-hint: '["<title>" | F<NNN>] [pasted request]'
---

# /{{PREFIX}}-req — 00 REQUIREMENT (gate, optional)

**Setup:** `AI=.ai` (code repo; in a worktree the main checkout's `.ai`) or `overlay/.ai` (workspace) · `PY` = `python3` (macOS / Linux) or `py -3` (Windows) · `FLOW="$PY $AI/scripts/flow.py"` · `WS` = workspace root (`realpath $AI/../..`) · asker = `git config user.name` → `$AI/TEAM.md` §2 (unknown → ask before recording a gate) · `$WS/scripts/share.sh --quiet` before writing feature state.
**Rules:** gate checks are enforced by `$FLOW check`; open `$AI/workflows/lifecycle.md` only at the section cited below, never the whole file. Answer in the user's language.

## Steps

1. **Get the original.** Ask for the client's exact words (paste, file, link). A summary / paraphrase from a teammate is not enough — ask for the source; if truly unavailable, record it and mark it "second-hand, from <name>".
2. **Create or reuse.** New request → `$WS/scripts/share.sh --quiet`, then `$FLOW new "<short title>" --req --owner <asker>`. Additional message on an existing feature → open its `REQ-<NNN>.md` and add a new dated block under "Verbatim request".
3. **Fill `REQ-<NNN>.md`.** Source, sender, received date; paste the request **verbatim** (keep language, typos, formatting). Never put secrets / personal data: replace them with `[redacted: <kind>]` (`$AI/context/01-org/data-handling.md`). Add an internal translation only when useful, marked as such.
4. **Find gaps.** Read the request against `$AI/knowledge/domain.md` and existing features (`$FLOW board --all`): ambiguities, conflicts with earlier decisions, missing info (who, when, which screens, volumes, deadline). Add them to "Questions sent to the client"; offer a draft message in the client's language (draft — the CTL / PM sends it).
5. **Confirmation.** `Client confirmed:` stays `pending` until the client confirms the understanding (answer, written OK). Then set `yes — <date, how>` and copy the answers verbatim into the table.
6. **Gate.** `$FLOW check F<NNN>`; green → `$FLOW gate F<NNN> --result PASS --by <asker>` → next `/{{PREFIX}}-define F<NNN>`. Not confirmed → stop here and say what is waiting on the client (it shows in `/{{PREFIX}}-status` "waiting on client").

The size (0 / `lite` / `full`) is decided at Define; with `--req` the feature starts as `full` and `/{{PREFIX}}-define` may switch it.

Write only `REQ-<NNN>.md` (and the feature folder). No spec, no estimate at this stage.
