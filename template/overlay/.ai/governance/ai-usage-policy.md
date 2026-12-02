# Team AI usage policy

## Encouraged
- Use AI for analysis, coding, review, testing, documentation, draft translations.
- Turn effective ways of working into `.ai/playbooks/` entries or skills.
- Record new findings in `.ai/memory/facts.md`.

## Mandatory
- Use only the tools allowed in `.ai/context/01-org/security-policy.md`.
- Whoever uses AI is accountable as if they wrote it; understand the code before merging.
- Review AI code with `ai-code-review-checklist.md`.
- Mention AI use in the PR description (`.ai/templates/pull-request.md`).
- Report real test results (PASS / FAIL / NOT RUN); never accept an AI claiming "it passes" without a log.

## Forbidden
- Putting secrets, env files, tokens or users' personal data into AI.
- Letting AI commit / push / deploy / change the client repo's configuration without an explicit request.
- Sending AI-generated content to the client before the owner (CTL / PM) has reviewed it.

## If sensitive data went into AI by mistake
1. Tell <Tech Lead> immediately. 2. Rotate the exposed secret. 3. Record it in `.ai/memory/facts.md` and update this policy.
