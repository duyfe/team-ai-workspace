# Finding a root cause

Open this when a test fails for a reason you cannot name, a bug is reported, or a fix did not work. No fix before the cause is confirmed.

1. **Read the whole error**: message, stack trace, first failure rather than the last.
2. **Reproduce it** with the smallest command or test, and note how often it fails. Cannot reproduce → collect more data; do not guess. Remove secrets and personal data from logs before using them.
3. **Look at what changed**: recent commits, dependencies, configuration, environment. Check `.ai/memory/facts.md` for a known trap.
4. **Locate it.** Across several parts (UI → API → database), check what enters and leaves each one until you find the first wrong value. Then go back to where that value was created.
5. **Compare** with similar code that works, and list the differences.
6. **One hypothesis at a time**: "X causes this because Y". Test it with the smallest change; undo it when wrong.
7. **Fix the cause, not the symptom.** First a test that fails because of the bug, then the fix, then the related tests again.
8. **After 3 failed fixes, stop.** The design or an assumption is probably wrong: write down what you ruled out and ask the user.

Record: cause and evidence in the task log; a trap others could hit → `.ai/memory/facts.md`.
