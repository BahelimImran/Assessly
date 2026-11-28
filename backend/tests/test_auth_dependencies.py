"""FastAPI auth dependencies: where the access token may come from, and role checks."""
import asyncio

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

import app.services.auth_dependencies as deps
from helpers import make_request

ALICE = deps.AuthPrincipal(user_id="alice", internal_user_id="uid-1", role="user")


@pytest.fixture
def token_resolves_to_alice(monkeypatch):
    monkeypatch.setattr(deps, "_principal_from_token", lambda token: ALICE)


def _principal(request, credentials=None):
    return asyncio.run(deps.get_current_principal(request=request, credentials=credentials))


def test_missing_token_is_401():
    with pytest.raises(HTTPException) as exc:
        _principal(make_request())
    assert exc.value.status_code == 401


def test_bearer_header_token_is_accepted(token_resolves_to_alice):
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="valid")
    assert _principal(make_request(), creds) == ALICE


@pytest.mark.xfail(strict=True,
                   reason="BUG: access token accepted from ?access_token= query param, leaks into "
                          "logs/history (auth_dependencies.py:51). SSE already uses stream tokens.")
def test_query_param_access_token_is_rejected(token_resolves_to_alice):
    with pytest.raises(HTTPException) as exc:
        _principal(make_request("access_token=valid"))
    assert exc.value.status_code == 401


@pytest.mark.parametrize("dependency,role", [
    (deps.require_user, "guest"),
    (deps.require_admin, "user"),
    (deps.require_admin, "guest"),
])
def test_role_guards_return_403(dependency, role):
    principal = deps.AuthPrincipal(user_id="x", internal_user_id="uid-x", role=role)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(dependency(principal=principal))
    assert exc.value.status_code == 403


def test_admin_passes_admin_guard():
    admin = deps.AuthPrincipal(user_id="root", internal_user_id="uid-0", role="admin")
    assert asyncio.run(deps.require_admin(principal=admin)) == admin
