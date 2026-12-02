# memory/facts.md — Project memory

> **Non-obvious** findings by people or the AI, so nobody has to find them again.
> **Write when:** it took >10 minutes to find; a document is wrong/missing; there is a trap; a small decision not worth an ADR.
> **Format:** one line each · `- [YYYY-MM-DD] [tag] Finding → consequence / what to do (source)`
> **Clean-up:** monthly, move stable lines into `.ai/context/` or `.ai/rules.md` and delete them here.
> The file merges as union on pull (`.gitattributes`): add lines, avoid editing old ones.

## Environment & infrastructure
- [{{TODAY}}] [workspace] `share.sh` (`pull --rebase`) also prints "CONFLICT" on network errors — read the error line above it; if `git merge-base --is-ancestor origin/{{WS_BRANCH}} {{WS_BRANCH}}` holds, a plain `git push` is enough (template)
- [{{TODAY}}] [repo] Worktrees of the code repo have no `.ai` symlink → use `.ai` from the main checkout (`git rev-parse --path-format=absolute --git-common-dir`) (template)

## Code & architecture

## Business

## Process & tools
