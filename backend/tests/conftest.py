"""Shared fixtures. Unit and API tests run with no Redis, Postgres, Qdrant, Ollama or Langfuse."""
import os

# Must be set before any `app.*` import: config.py reads env at import time,
# and load_dotenv() does not override variables that are already set.
os.environ["OTEL_SDK_DISABLED"] = "true"        # no span export to Jaeger
os.environ["AUTO_CREATE_DB_TABLES"] = "false"   # no Postgres on startup
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-32b")

from contextlib import contextmanager

import pytest

import app.core.langfuse as langfuse_module


class _FakeTrace:
    def update(self, **kwargs):
        pass


class _FakeLangfuse:
    def trace(self, **kwargs):
        return _FakeTrace()


# get_langfuse() returns the cached client if one is set, so this stops
# the real client (and its network calls) from ever being created.
langfuse_module._langfuse = _FakeLangfuse()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    # Not used as a context manager, so startup events (init_db) do not run.
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def as_user():
    """Call as_user("bob") or as_user("root", role="admin") to authenticate API requests."""
    from app.main import app
    from app.services import auth_dependencies as deps

    def _set(user_id: str, role: str = "user"):
        principal = deps.AuthPrincipal(user_id=user_id, internal_user_id=f"id-{user_id}", role=role)
        for dep in (deps.get_current_principal, deps.allow_guest_query_only,
                    deps.require_user, deps.require_admin):
            app.dependency_overrides[dep] = lambda p=principal: p
        return principal

    yield _set
    app.dependency_overrides.clear()


class FakeSession:
    def __init__(self, scalar=None):
        self._scalar = scalar
        self.added = []

    def scalar(self, *args, **kwargs):
        return self._scalar

    def get(self, *args, **kwargs):
        return self._scalar

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass


@pytest.fixture
def fake_session_scope():
    """fake_session_scope(scalar=obj) returns a session_scope() replacement whose session.scalar() returns obj."""

    def _factory(scalar=None):
        session = FakeSession(scalar=scalar)

        @contextmanager
        def _scope():
            yield session

        _scope.session = session
        return _scope

    return _factory
