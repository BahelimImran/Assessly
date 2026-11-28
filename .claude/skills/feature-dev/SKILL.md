---
name: feature-dev
description: Plan and build a new feature in the Assessly backend or frontend (endpoint, service, worker job, agent tool, MCP tool, config option, UI flow) so it keeps the project rules - user isolation with a cross-user test, config from env, failures degrade instead of crashing, Alembic migrations for schema changes, and a README that matches the code. Use when asked to add, build or implement a feature, endpoint, tool, integration or setting, or to extend the query or ingest pipeline.
---

# feature-dev

Deliver a **working, tested feature that keeps the `CLAUDE.md` rules**. Plan first, agree the plan, then build.

## 1. Understand and plan (before code)

1. Read `CLAUDE.md`, and `docs/planning/Assessly_Review_and_Agentic_Roadmap.md` if present (private, may be missing) to see where the feature fits.
2. Find the nearest existing example and copy its shape:
   - endpoint → `backend/app/api/query.py` or `ingest.py`
   - auth dependency → `app/services/auth_dependencies.py` (`require_user`, `require_admin`, `allow_guest_query_only`)
   - background work → Redis Streams workers (`app.worker`, `app.query_worker`)
   - SSE progress → stream tokens (`stream_token_service.py`), never access tokens in URLs
3. Write a short plan for the user: what changes where, new env vars, schema changes, new dependencies, and the test list. **Ask before building** if the feature changes the API contract, the data model, auth, or adds a paid/external service.

## 2. Checklist while building

| Area | Rule |
|---|---|
| **Isolation** | Every Postgres query, Qdrant search and Redis job lookup is filtered by the caller's `user_id`. Only `require_admin` routes may skip it. |
| **Auth** | Pick the dependency on purpose. Guests may only query. Tokens go in the `Authorization` header, never in query params. |
| **Config** | New settings go in `app/core/config.py` via `os.getenv` with a safe default. No secrets in code, tests or logs. |
| **Failure** | Model, eval, vector-store and tracing calls can fail, time out or return `None`. Handle each; return a degraded result or a clear 4xx/5xx, never an unhandled 500. |
| **Schema** | Postgres changes need an Alembic migration (`alembic revision --autogenerate -m "..."`), reviewed by hand, with a downgrade. |
| **Qdrant payload** | New filter fields must match stored payload keys exactly (see the `source_file` / `page` known issue). |
| **Dependencies** | Add to **both** `backend/requirements.txt` and `requirements.lock.txt`. Both are **UTF-16**: read and write them as utf-16. |
| **Eval** | LLM-as-judge (RAGAS) stays offline in tests/CI, never in the request path. |
| **Observability** | Add OTel spans / Langfuse traces where the neighbours do; tracing must be optional and never crash the request. |
| **Agent / MCP tools** | Each tool takes `user_id` from the authenticated principal, never from model-supplied arguments. Destructive actions need explicit approval. Set loop and timeout limits. |

## 3. Tests (with the `qa-api-tests` skill)

Minimum for each feature:
- Happy path.
- Input validation (bad / missing fields → 4xx).
- Auth: no token → 401, wrong role → 403.
- **Cross-user isolation test**: user B can't read or change user A's data (403/404). Required for every new endpoint.
- Each downstream failure (model error, timeout, `None`) degrades as designed.

Run `venv\Scripts\python -m pytest -q` from `backend/` and paste the summary line. For UI changes, also run the app (`/run`) and check the flow in the browser, or say that you couldn't.

## 4. Finish

- Update `README.md` only for behaviour that is actually wired in.
- Update `CLAUDE.md` if the stack, request flow, commands or rules changed.
- Suggest `/code-review` (and `/security-review` for auth, isolation, uploads or tools).
- Commit only when asked; one logical change per commit.

## Report back

What was built, files changed, new env vars / migrations / dependencies, test summary line, and anything left out or deferred.
