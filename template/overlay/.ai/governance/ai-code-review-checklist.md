# Review checklist for AI-generated code

## Correctness
- [ ] I understand what every piece of code does
- [ ] The logic matches the spec, no "guessed" business rules
- [ ] Edge cases handled: null, empty, network errors, timeouts
- [ ] No leftover code or unused functions

## Security
- [ ] No hard-coded secrets
- [ ] Input is validated (SQL injection, XSS...)
- [ ] No sensitive data in logs
- [ ] New libraries (if any) exist, have the right name, are maintained, have a suitable license

## Consistency
- [ ] Follows `coding-conventions.md`
- [ ] Uses libraries/patterns already in the project, no new patterns of its own
- [ ] Does not contradict accepted ADRs (`.ai/index/decisions.md`)

## Tests
- [ ] Tests exist and check real behaviour (not just written to pass)
- [ ] Tests fail when the code is wrong

## Specific to {{PROJECT}}
- [ ] Follows `.ai/rules.md`
- [ ] No edits to someone else's hot files; hot-file entries listed in the PR
- [ ] (Add project-specific checks: framework, i18n, rendering, performance…)
