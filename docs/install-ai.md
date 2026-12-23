# Installing aiw — runbook for an AI agent

> For: an AI agent (Claude Code or another) asked to "set up aiw", "add project X", "join the team", "link X to my repo" or "upgrade X to the knowledge layer".
> The people's version, with the same steps explained: [install.md](install.md). The `/aiw-add` skill loads this file.

## Rules (they override convenience)

1. **The person decides; you run and report.** Ask only for what is missing: names, URLs, paths. Never invent a URL, team name, project name or member.
2. **Never commit, push, force, reset, stash, checkout or delete** in the hub, a workspace or a code repo unless the person asked for that exact action. When a step says *person commits*, print the command and stop.
3. **Dry-run first** when the command has `--dry-run`: `aiw <p> install`, `aiw <p> sync`, `aiw sync`, `aiw <p> migrate knowledge`, `aiw share`. Show the output, then run it for real if nothing is surprising. If something is surprising (files deleted, files outside the expected folder, `conflict`), ask.
4. **Never mark knowledge `verified`.** Run `know.py verify` only when a named person says they checked that file. Use their name in `--by`; it must match a member in `TEAM.md` §2, otherwise `verify` refuses. Never add a member to make it pass.
5. **No secrets.** Never read, print or write `.env*`, tokens or credentials. In knowledge files, write where a secret lives (name, store) and never its value. `know.py check` fails on secret-looking values: fix the file, never weaken the check.
6. **One project per workspace.** Never copy another project's names, numbers or files into a workspace.
7. **Report real output.** For every check, report PASS / FAIL / NOT RUN with the reason. Never paraphrase a failure into a success.
8. Run `aiw` from the team folder (any subfolder works). Without the `aiw` link, use `bin/aiw` (Windows cmd / PowerShell: `bin\aiw`). Python in the workspace scripts: `python3` on macOS / Linux, `py -3` on Windows.

## Step 0 — find where you are

```bash
bin/aiw doctor            # prints "tool repo (upstream)" or "team instance '<team>'" + health
```
```bash
bin/aiw list              # projects registered on this machine
```

| `doctor` says / person wants | Go to |
|---|---|
| `tool repo (upstream)`, and the person wants a team | A |
| `team instance …`, new machine (`aiw list` empty, `projects.json` has projects) | B |
| add or join a project | C |
| link a project into a code repo | D |
| the project's doctor says `no .ai/knowledge/_meta.yaml` or `know.py missing` | E |
| `doctor` fails on prerequisites | fix them first ([install.md §1](install.md#1-prerequisites)); for things needing admin rights or the person's password, tell them the exact command |

## A — Make the team repo (once per team)

Ask for: the team name and the team repo URL. The repo must be **empty**; check with `git ls-remote <url>`, which should print nothing.

```bash
bin/aiw init --name "<team>" --remote <team repo url>
```

- Expect: `aiw.team.json`, `TEAM.md`, `projects.json`, knowledge folders, plus two printed commands (venv, `claude mcp add`). **Do not run those two.** They install packages and change the person's Claude config. Show them to the person.
- Offer to draft `TEAM.md` from what the person tells you: members, roles, git usernames.
- Check: `bin/aiw leaks` → `no leaks`; `bin/aiw doctor` → `team instance '<team>'`, no FAIL.
- Person commits: `git add -A && git commit -m "team: init" && git push -u origin main`.

## B — A teammate's machine

```bash
bin/aiw init
```
```bash
bin/aiw add --all
```

- `aiw init` without `--name` changes no team data.
- For every `skip <p>: no remote recorded` line, tell the person who to ask (the line names them).
- Check: `bin/aiw status` lists the projects. Then continue with D for each project the person codes on.

## C — Add a project

Ask for: the project name (`<p>`: lowercase, digits, dash), and whether a workspace repo exists.

| Answer | Run |
|---|---|
| exists on GitHub | `bin/aiw add --name <p> --remote <url>` |
| new, with an empty remote | `bin/aiw add --name <p> --remote <url> --project "<Full name>" --code-repo <repo folder name> [--track …] [--base-branch …]` |
| new, no remote yet | the same without `--remote`; later `bin/aiw <p> remote <url>` |
| a folder already on disk | `bin/aiw add --name <p> --path <folder> --project … --code-repo … --prefix … --track …` |

`--code-repo` is the code repo's folder name (also the first knowledge component). If the person does not know `--track` or `--base-branch`, ask once, or say you are keeping the defaults (`main`, `main`).

After a **new** workspace:

1. Draft, then let the person review:
   - `overlay/AGENTS.md`;
   - `overlay/.ai/knowledge/<repo>/codebase-map.md`, `tech-stack.md`, `architecture.md` (read the code repo for these);
   - `overlay/.ai/knowledge/_meta.yaml` (`repo_url`, from `git -C <repo> remote get-url origin`).

   Each knowledge file needs a real 1–2 sentence `summary:` and `verification: {status: unverified}`. Leave `TEAM.md` members, client and business rules (`domain.md`) to the person, or ask; never guess them.
2. New documents: `python3 overlay/.ai/scripts/know.py new doc <component> <scope> --title "…"`; ADRs: `know.py new adr "<title>" --component <c>`. Never hand-write the frontmatter of a new file.
3. Check: `python3 overlay/.ai/scripts/know.py check` → `0 error(s)` (warnings: list them for the person).
4. Person commits and pushes the workspace. In a team repo, the person runs `bin/aiw share` (it records the project for teammates).

## D — Link into the code repo

Ask for: the code repo path. Check that it is a git repo (`git -C <repo> rev-parse --show-toplevel`).

1. Check what the code repo ignores: `git -C <repo> check-ignore -q .ai CLAUDE.md AGENTS.md .claude .agents`. If any path is not ignored:
   - say so;
   - offer the local, uncommitted fix: append the missing paths to `<repo>/.git/info/exclude`.

   Never edit the code repo's `.gitignore` unless the person asks.
2. Preview, then install:

```bash
bin/aiw <p> install <repo> --dry-run
```
```bash
bin/aiw <p> install <repo>
```

3. Check:

```bash
bash "$(bin/aiw <p> path)/scripts/doctor.sh" <repo>
```

   - Expect `result: 0 fail`. Report every `FAIL` and `WARN` line as printed.
   - The `knowledge:` line: `OK`; `WARN` (e.g. empty `repo_url`, ADR proposed too long, old verification); or `FAIL` → run `know.py check` and fix the listed lines.
4. Tell the person what is next: open their AI tool in `<repo>`. Claude Code: approve the `CLAUDE.md` import the first time. Another tool: `template/docs/09-ai-tools.md`.

## E — Upgrade a workspace to the knowledge layer

Precondition: `git -C "$(bin/aiw <p> path)" status --porcelain` is empty. If it is not, stop and ask the person to commit or share first. Never stash.

```bash
bin/aiw <p> sync --dry-run
```
```bash
bin/aiw <p> sync
```

If `.aiw-new` files appear, list them. Merging them is the person's call: offer to show each diff.

Next the person commits the sync. You can run it only if they asked: `git -C <ws> add -A && git -C <ws> commit -m "chore: aiw sync"`.

```bash
bin/aiw <p> migrate knowledge --dry-run
```
```bash
bin/aiw <p> migrate knowledge
```

Then, with the person:

1. **Fill each `summary: TODO`.** Read that file's body, write 1–2 sentences, show them.
2. **Check each ADR.** Propose `type` and `affects` from the ADR text, then let the person confirm.
3. **Seed files.** Diff `TEAM.md` §5 and `overlay/AGENTS.md` against `template/overlay/.ai/TEAM.md` and `template/overlay/AGENTS.md`. Propose only the knowledge-lookup lines; these files are never synced.
4. **Check knowledge.** Run `know.py check` until it reports `0 error(s)`.
5. **Commit.** The person reviews `git diff --stat`, then commits and shares.

`migrate` lines and their meaning:

| Line | Meaning |
|---|---|
| `move A → B` | file moved, frontmatter converted |
| `skip … already exists` | both exist; list them for a manual merge, never overwrite |
| `rewrite F (links …)` | links updated in a seed file |
| `remove …adr-0000-template.md` | old template; replaced by `templates/knowledge/adr.md` |
| `nothing to migrate` | already done |

## Final report (always)

```
aiw setup — <team> · <what was done: A/B/C/D/E>
Ran:      <commands, in order>
Checks:   aiw doctor PASS|FAIL · doctor.sh <p> PASS|FAIL (n fail, n warn) · know.py check PASS|FAIL (n errors, n warnings)
Not run:  <venv / mcp add / commits / pushes — and why: the person's to run>
Person to do: <commit + push commands with paths · TODO summaries · ADR type/affects · TEAM.md members>
```
