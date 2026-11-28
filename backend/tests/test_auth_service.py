"""auth_service: registration rules and JWT access tokens (Postgres stubbed)."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

import app.services.auth_service as auth_service
from helpers import make_user


# --- registration ---

def test_register_new_user(monkeypatch, fake_session_scope):
    scope = fake_session_scope(scalar=None)
    monkeypatch.setattr(auth_service, "session_scope", scope)

    user = auth_service.register_user("  alice  ", "correct-horse-1", "Alice@Example.com")

    assert user["external_id"] == "alice"
    assert user["role"] == "user"
    assert user["email"] == "alice@example.com"
    stored = scope.session.added[0]
    assert stored.password_hash != "correct-horse-1"
    assert auth_service.verify_password("correct-horse-1", stored.password_hash)


@pytest.mark.parametrize("username,password,detail", [
    ("al", "long-enough-1", "Username must be at least 3 characters."),
    ("alice", "short", "Password must be at least 8 characters."),
    ("demo_user", "long-enough-1", "This username is reserved."),
])
def test_register_rejects_invalid_input(username, password, detail):
    with pytest.raises(HTTPException) as exc:
        auth_service.register_user(username, password)
    assert exc.value.status_code == 400
    assert exc.value.detail == detail


def test_register_existing_user_with_password_is_rejected(monkeypatch, fake_session_scope):
    existing = make_user(password_hash=auth_service.hash_password("original-pass-1"))
    monkeypatch.setattr(auth_service, "session_scope", fake_session_scope(scalar=existing))

    with pytest.raises(HTTPException) as exc:
        auth_service.register_user("alice", "attacker-pass-1")
    assert exc.value.status_code == 409


@pytest.mark.xfail(strict=True,
                   reason="BUG: register_user sets a password on any existing user without one "
                          "(account takeover; auth_service.py:147-156)")
def test_register_cannot_claim_existing_passwordless_user(monkeypatch, fake_session_scope):
    existing = make_user(password_hash=None, role="admin")
    monkeypatch.setattr(auth_service, "session_scope", fake_session_scope(scalar=existing))

    with pytest.raises(HTTPException) as exc:
        auth_service.register_user("alice", "attacker-pass-1")
    assert exc.value.status_code == 409


# --- access tokens ---

USER = {"id": "uid-1", "external_id": "alice", "role": "user"}


def test_access_token_round_trip():
    payload = auth_service.decode_access_token(auth_service.create_access_token(USER))
    assert payload["sub"] == "alice"
    assert payload["uid"] == "uid-1"
    assert payload["type"] == "access"


def _token(_secret=None, **claims):
    now = datetime.now(timezone.utc)
    payload = {"sub": "alice", "uid": "uid-1", "role": "user", "type": "access",
               "iat": int(now.timestamp()), "exp": int((now + timedelta(minutes=5)).timestamp())}
    payload.update(claims)
    return jwt.encode(payload, _secret or auth_service.JWT_SECRET_KEY,
                      algorithm=auth_service.JWT_ALGORITHM)


@pytest.mark.parametrize("token_kwargs,detail", [
    ({"type": "refresh"}, "Invalid token type"),
    ({"exp": int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp())}, "Access token expired"),
    ({"_secret": "some-other-secret-key-of-32-bytes!"}, "Invalid access token"),
])
def test_bad_access_tokens_are_rejected(token_kwargs, detail):
    with pytest.raises(HTTPException) as exc:
        auth_service.decode_access_token(_token(**token_kwargs))
    assert exc.value.status_code == 401
    assert exc.value.detail == detail


def test_garbage_token_is_rejected():
    with pytest.raises(HTTPException) as exc:
        auth_service.decode_access_token("not-a-jwt")
    assert exc.value.status_code == 401
