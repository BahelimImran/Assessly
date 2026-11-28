---
name: qa-api-tests
description: Write or extend pytest tests for a Python/FastAPI backend, covering service functions, API endpoints, auth and user isolation, error handling and regression tests for known bugs, with all external services (LLMs, vector DB, Redis, Postgres, tracing) stubbed. Use when asked to add backend tests, cover an endpoint or bug with a test, write a regression test, check auth or data isolation, or build the test safety net before a refactor.
---

# qa-api-tests

Produce **runnable pytest code**, not a test plan. CI makes the pass/fail decision.

## Before writing anything

1. Read `CLAUDE.md` for the stack, the isolation rules, the known issues and the test command.
2. Read the existing `backend/tests/conftest.py` and reuse its fixtures (`client`, `as_user`, `fake_session_scope`). Don't create parallel fixtures.
3. Read the code under test, plus the callers that consume its return value. Many bugs sit in what the caller assumes about that value.

## Which layer to test at

| What you're testing | Layer | How |
|---|---|---|
| Pure logic (routers, parsers, builders, validators) | Unit | Call the function directly |
| A function that calls a model, DB or vector store | Unit with stubs | Use `monkeypatch` on the name **in the module where it is used** |
| HTTP contract, status codes, auth, isolation | API | `client` fixture + `app.dependency_overrides` |
| Real Postgres/Redis/Qdrant behaviour | Integration | Mark with `@pytest.mark.integration`; it is skipped unless the services are up |
| Answer quality (faithfulness, recall) | **Not here** | Belongs to the `qa-ai-eval` skill |

## Rules

- **No network in unit or API tests.** Stub Ollama, Qdrant, Redis, Postgres and Langfuse, so tests run on a laptop with no services running.
- **Test behaviour through the public seam:** the return value, the HTTP response or the exception. Avoid asserting on internal calls unless the call *is* the behaviour, for example "the search is called with the user_id filter".
- **Every endpoint that returns user data gets an isolation test:** user B gets 403 or 404 on user A's resource, and an admin is allowed.
- **Every bug gets a regression test** named after the expected behaviour, for example `test_question_containing_which_is_not_small_talk`.
- **Known, unfixed bugs** use `@pytest.mark.xfail(strict=True, reason="BUG: <one line> (<file>:<line>)")`. Strict mode makes the test fail once the bug is fixed, so the marker gets removed. Never use plain `skip` for a bug.
- **Also add a passing guard test** next to each bug test for the behaviour that must stay working. This stops a fix from going too far (for example, "hi" must still route to small talk).
- **AI calls are non-deterministic.** Here, stub them with fixed outputs and test how the code handles the result: success, error string, `None`, malformed JSON or a timeout.
- Keep each test independent: no shared state, no ordering. Use `monkeypatch` so patches are undone automatically.
- Async functions: call them with `asyncio.run(...)` inside a normal test, unless the project already uses pytest-asyncio.

## Workflow

1. List the scenarios first, in a comment or your reply: happy path, input validation, auth (none / wrong role / other user), downstream failure, and known bugs.
2. Write the tests in `backend/tests/test_<area>.py`.
3. Run `venv\Scripts\python -m pytest -q` from `backend/` and paste the summary line.
4. Report the results in three groups: what passed, which `xfail`s document bugs, and anything that failed unexpectedly. An unexpected failure is either a newly found bug or a broken test. Say which.

## References

- `references/patterns.md` has stub and fixture patterns: monkeypatching module names, fake DB sessions, dependency overrides, async fakes, and stubbing LLM responses.
