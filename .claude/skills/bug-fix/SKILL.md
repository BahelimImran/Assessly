---
name: bug-fix
description: Fix a reported or known bug in the Assessly codebase end to end. Confirm the bug is real, pin it with a failing regression test, make the smallest fix, remove its strict-xfail marker, run the full suite, and update CLAUDE.md, the README and the QA plan so they match the code. Use when asked to fix a bug, a known issue, a failing or xfail test, a crash, a security hole or a review finding, or when a bug list needs working through.
---

# bug-fix

The goal is a **verified fix with a regression test and docs that match the code**. A code change alone does not count as done.

## 0. Before touching code

1. Read `CLAUDE.md`: rules, known issues, test command.
2. **Confirm the bug is real in the current code.** Bug lists go stale. Open the file and line the report names. If the bug is already gone, don't "fix" it: correct the stale doc entry, add a guard test if none exists, and report it as stale.
3. Read the code **and its callers**. Many bugs are a caller assuming a return shape (`dict` vs error string, value vs `None`).
4. Look for an existing regression test: `grep -rn "xfail" backend/tests`, and grep for the function name.

## 1. Pin the bug with a test

- If a strict xfail already covers it, use that test.
- If not, write one with the `qa-api-tests` conventions (`.claude/skills/qa-api-tests/SKILL.md`): name the test after the expected behaviour, stub all external services, and add a **guard test** for the behaviour that must keep working (stops over-fixing).
- Run it and see it fail (or XFAIL) **before** fixing. A test that never failed proves nothing.

## 2. Fix

- Make the **smallest change** that fixes the root cause. Don't refactor the neighbourhood in the same commit.
- Keep these `CLAUDE.md` rules while fixing:
  - **User isolation:** never widen a query, search or job lookup beyond the caller's `user_id`.
  - **No secrets in code:** read from env (`os.getenv`). Never print, log or commit a key value, including in comments, tests and commit messages.
  - **Degrade, don't crash:** model, eval and tracing calls can fail, time out or return `None`. Callers fall back and log a warning.
- **Secrets that were committed:** removing them from code is not enough, because git history keeps them. Tell the user to rotate the key. You cannot do that for them.
- If the fix changes a public contract (API response, env var, auth behaviour), check the frontend (`frontend/src`) for callers.

## 3. Verify

1. Delete the `@pytest.mark.xfail(...)` marker from the now-passing test. Strict xfail turns an XPASS into a failure, so leaving it fails the run.
2. From `backend/`, run the whole suite: `venv\Scripts\python -m pytest -q`. Paste the summary line.
3. Any unexpected failure is either a regression from the fix or a newly found bug. Say which; don't hide it with a new xfail unless it really is a separate, pre-existing bug.

## 4. Sync the docs

- `CLAUDE.md` → "Known issues": remove or reword the entry.
- `README.md`: only claim behaviour that is now wired in. Remove any caveat the fix made untrue.
- `docs/planning/*.md` (private, may be missing): update bug lists that mention it.
- If a new env var was added, document it next to the others (README / `.env.example` if present). Never put a real value there.

## 5. Commit

- One commit per bug: `Fix <behaviour> (<file>)`, with a short body saying the root cause and the test that covers it.
- Commit only when the user asked for commits. Don't push unless asked.
- For auth, secrets or isolation fixes, suggest `/security-review`. For anything non-trivial, suggest `/code-review`.

## Report back

For each bug: **real / stale**, root cause in one line, the fix, the test that covers it, and doc changes. Then the pytest summary line, and any follow-ups (e.g. "rotate the Langfuse key").
