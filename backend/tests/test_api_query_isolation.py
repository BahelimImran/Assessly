"""/query API: a user can only see their own query jobs (Redis stubbed)."""
import pytest

import app.api.query as query_api

ALICE_JOB = {"job_id": "j1", "user_id": "alice", "status": "completed",
             "progress": "100", "retry_count": "0"}


@pytest.fixture
def alice_job(monkeypatch):
    async def fake_get_query_job(job_id):
        return dict(ALICE_JOB) if job_id == "j1" else None

    monkeypatch.setattr(query_api, "get_query_job", fake_get_query_job)


def test_owner_can_read_job(client, as_user, alice_job):
    as_user("alice")
    r = client.get("/query/jobs/j1")
    assert r.status_code == 200
    assert r.json()["progress"] == 100  # parsed from Redis string


def test_other_user_cannot_read_job(client, as_user, alice_job):
    as_user("bob")
    assert client.get("/query/jobs/j1").status_code == 403


def test_admin_can_read_any_job(client, as_user, alice_job):
    as_user("root", role="admin")
    assert client.get("/query/jobs/j1").status_code == 200


def test_unknown_job_is_404(client, as_user, alice_job):
    as_user("alice")
    assert client.get("/query/jobs/nope").status_code == 404


def test_other_user_cannot_get_stream_token(client, as_user, alice_job):
    as_user("bob")
    assert client.post("/query/jobs/j1/stream-token").status_code == 403


def test_stream_without_valid_token_is_403(client, alice_job, monkeypatch):
    monkeypatch.setattr(query_api, "validate_stream_token", lambda **kw: None)
    assert client.get("/query/jobs/j1/stream?stream_token=forged").status_code == 403


def test_me_requires_auth(client):
    assert client.get("/auth/me").status_code == 401
