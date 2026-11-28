# CLAUDE.md

Assessly is a document Q&A (RAG) app. Users upload PDFs, and the app answers questions about them with citations. The goal is to turn it into an agentic paid product (tools + MCP). See `docs/planning/Assessly_Review_and_Agentic_Roadmap.md` and `docs/planning/QA_Skills_Plan_and_Order.md`. Other project notes are in `docs/` (architecture, implementation, phases, setup-deployment). `docs/` is private and gitignored, so it exists only on the owner's machine and may be missing in other clones.

## Stack

- **Backend:** FastAPI (Python 3.11) in `backend/app`. The import root is `backend/`, so code imports `app.*`.
- **Workers:** `python -m app.worker` handles ingestion and `python -m app.query_worker` handles queries. Both consume Redis Streams with consumer groups and reclaim stale jobs.
- **Storage:**
  - Postgres (SQLAlchemy 2 + Alembic) stores users, refresh tokens, documents, upload sessions, jobs and datasets.
  - Qdrant stores `child_chunks` (dense bge-m3 + sparse BM25, hybrid search merged with RRF) and `parent_chunks` (payload only).
  - Redis stores job state, the streams, pub/sub logs, rate limits and stream tokens.
- **Models:** Ollama.
  - `LLM_MODEL` (qwen2.5:7b) writes answers.
  - `QUERY_ROUTER_LLM_MODEL` (llama3.2:3b) is the router.
  - `ANSWER_VERIFICATION_LLM_MODEL` (gemma3:4b) is used for RAGAS and verification.
  - `EMBED_MODEL` (bge-m3) makes embeddings.
- **Parsing:** Docling, which builds parent sections and child chunks.
- **Observability:** OpenTelemetry to Jaeger (`app/core/tracing.py`) and Langfuse (`app/core/langfuse.py`).
- **Frontend:** Angular in `frontend/` (`npm start`, which runs `ng serve`).

## Request flow

- **Ingest:** `POST /ingest` saves the file and creates a Redis job, then `app.worker` runs `rag_service.ingest_pdf`. That parses with Docling, builds chunks, embeds them and upserts to Qdrant.
- **Query:**
  1. `POST /query/` creates a query job (filters always include `user_id`), and `app.query_worker` runs `rag_service.generate_answer`.
  2. The answer is generated through: `hybrid_router` → `query_rag` (hybrid search, then parent chunks) → `create_prompt` → `call_llm` → `ragas_evaluation`.
  3. Progress goes out over Redis pub/sub. The frontend gets a short-lived **stream token** (`POST /query/jobs/{id}/stream-token`) and opens SSE at `/query/jobs/{id}/stream?stream_token=...`.
- **Auth:**
  - JWT access tokens (`app/services/auth_service.py`) are passed as a Bearer header.
  - Refresh tokens are hashed, rotated and kept in an httpOnly cookie at path `/auth`.
  - Roles are `user`, `admin` and `guest`. A guest can only query.

## Rules (do not break)

- **User isolation:** every Qdrant search, Postgres query and Redis job lookup must be scoped to the caller's `user_id`. Admins are the only exception. Every new endpoint needs a test that one user can't read another user's data.
- **No secrets in code.** Load keys from env vars (`backend/.env`, which is gitignored). Never print or commit key values.
- **The README must match the code.** Don't claim a feature (verifier, retries, reranker, guardrails) unless it is wired into the query path.
- **Failures must degrade, not crash.** Model and eval calls can fail or time out. Callers must handle error and `None` results.
- Keep LLM-as-judge evaluation (RAGAS) **offline** (tests/CI), not in the user request path.

## Commands

```powershell
# infrastructure
docker compose up -d redis qdrant postgres worker query_worker

# backend (from backend/)
python -m venv venv; venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# tests (from backend/), with no Redis/Postgres/Qdrant/Ollama needed
venv\Scripts\python -m pytest

# frontend (from frontend/)
npm install; npm start
```

Note: `backend/requirements.txt` (top-level pins, used by the Dockerfile) and `backend/requirements.lock.txt` (full `pip freeze`) are both saved as **UTF-16**, so grep can't read them. Decode them as utf-16. Add a new dependency to both. `tests/test_requirements.py` fails if app code imports a package that `requirements.txt` doesn't list. Check new pins with `pip install --dry-run --ignore-installed -r requirements.txt` (pip doesn't check conflicts between already-installed packages, so the venv can hide them).

## Tests

- Tests are in `backend/tests` and use the `qa-api-tests` skill's conventions (see `.claude/skills/qa-api-tests/SKILL.md`).
- Unit and API tests stub every external service: Ollama, Qdrant, Redis, Postgres and Langfuse. `conftest.py` turns off OTel export and the Langfuse client.
- Known bugs are recorded as `@pytest.mark.xfail(strict=True, reason="BUG: ...")`. When you fix a bug, remove its marker, because a strict xfail that starts passing fails the run.

## Known issues (as of 2026-11-28)

- **Langfuse key:** now read from env (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` or `LANGFUSE_BASE_URL`); without keys tracing is a no-op. The old key is still in git history, so it must be **rotated** in the Langfuse console.
- **Routers:**
  - The `llm_router.py` prompt and the rule router's `DOMAIN_KEYWORDS` are written for oilfield documents (and `"well"` also matches "as well").
- **Answer generation (`generate_answer`):**
  - The verify agent and retries are not wired in.
  - RAGAS still runs in the request path (should move offline), and `ragas_evaluation` reports failures with `print` instead of the logger.
  - `feedback = None` is passed to `call_llm`, which checks `feedback != ''`, so every prompt ends with "Previous answer had issues: None…".
  - When the model fails, `call_llm` returns a user-facing error string, which is then scored by RAGAS and shown with a confidence label.
- **Auth (`auth_service.py`):**
  - Two signups for the same username at once return 500 (the `IntegrityError` isn't mapped to 409). Usernames are case-sensitive, so `Admin` and `admin` can both exist.
  - Users created without a password (legacy `ensure_user` rows) can no longer claim their account through register, and there is no admin set-password route to replace that.
- **Docker:** docker-compose doesn't pass `LANGFUSE_HOST`, although the README says it works there (only `LANGFUSE_BASE_URL` reaches the containers).
- **requirements.txt vs lock:** `python-dotenv`, `pillow` and `pandas` are pinned to older versions in `requirements.txt` than the venv runs (see `requirements.lock.txt`), so Docker and local runs use different versions of them.
- **Ingest:** `prepare_upload_metadata` writes Postgres rows before the active-job limit check, so a 429 leaves orphan document/upload-session rows.
- **README:** claims guardrails, verify-agent retries and a caveated fallback that are not wired into the query path.
- **Search filters:** the query filters `file_name` and `page` don't match the stored payload keys (`source_file`, and no page number is stored).
- **Config:** rate limits and `LLM_CONCURRENCY_LIMIT` default to 0 (off), and `JWT_SECRET_KEY` defaults to `dev-only-change-me`.
