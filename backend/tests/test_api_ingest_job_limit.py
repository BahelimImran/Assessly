"""POST /ingest/: the per-user active-job limit follows MAX_ACTIVE_JOBS_PER_USER (no hardcoded value)."""
import pytest

import app.api.ingest as ingest_api


@pytest.fixture
def upload_pipeline(monkeypatch, tmp_path):
    """Stub validation, Postgres, Redis and the queue so only the job-limit logic is real."""
    calls = {"counted_for": None, "created": 0, "enqueued": 0}

    async def no_rate_limit(**kwargs):
        return None

    async def count_active_jobs(user_id):
        calls["counted_for"] = user_id
        return calls["active"]

    async def create_job(**kwargs):
        calls["created"] += 1

    monkeypatch.setattr(ingest_api, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(ingest_api, "enforce_fixed_window_rate_limit", no_rate_limit)
    monkeypatch.setattr(ingest_api, "validate_pdf_file", lambda f: None)
    monkeypatch.setattr(ingest_api, "validate_file_size", lambda p: None)
    monkeypatch.setattr(ingest_api, "validate_pdf_page_count", lambda p: 1)
    monkeypatch.setattr(ingest_api, "calculate_file_hash", lambda p: "hash-1")
    monkeypatch.setattr(ingest_api, "get_document_by_hash", lambda u, h: None)
    monkeypatch.setattr(ingest_api, "prepare_upload_metadata",
                        lambda **kw: {"document_id": "doc-1", "upload_session_id": "us-1"})
    monkeypatch.setattr(ingest_api.JobManager, "count_active_jobs_for_user", count_active_jobs)
    monkeypatch.setattr(ingest_api.JobManager, "create_job", create_job)
    monkeypatch.setattr(ingest_api, "enqueue_job",
                        lambda job: calls.__setitem__("enqueued", calls["enqueued"] + 1))

    def _set(limit, active):
        monkeypatch.setattr(ingest_api, "MAX_ACTIVE_JOBS_PER_USER", limit)
        calls["active"] = active
        return calls

    return _set


def _upload(client):
    return client.post("/ingest/", files={"file": ("kyc.pdf", b"%PDF-1.4 test", "application/pdf")})


@pytest.mark.parametrize("limit,active", [(3, 3), (3, 7), (1, 1)])
def test_upload_rejected_at_configured_limit(client, as_user, upload_pipeline, tmp_path, limit, active):
    as_user("alice")
    calls = upload_pipeline(limit=limit, active=active)

    r = _upload(client)

    assert r.status_code == 429
    assert f"Maximum allowed: {limit}" in r.json()["detail"]
    assert calls["counted_for"] == "alice"
    assert calls["created"] == 0 and calls["enqueued"] == 0
    assert list(tmp_path.iterdir()) == []  # the saved file is cleaned up


@pytest.mark.parametrize("limit,active", [(3, 2), (20, 12)])  # 12 active would fail a hardcoded ">= 10"
def test_upload_accepted_below_configured_limit(client, as_user, upload_pipeline, limit, active):
    as_user("alice")
    calls = upload_pipeline(limit=limit, active=active)

    r = _upload(client)

    assert r.status_code == 200
    assert calls["created"] == 1 and calls["enqueued"] == 1


def test_limit_zero_disables_the_check(client, as_user, upload_pipeline):
    as_user("alice")
    calls = upload_pipeline(limit=0, active=99)

    assert _upload(client).status_code == 200
    assert calls["counted_for"] is None
