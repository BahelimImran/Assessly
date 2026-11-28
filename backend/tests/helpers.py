"""Small builders shared by tests (import with `from helpers import ...`)."""
from types import SimpleNamespace

from starlette.requests import Request


def make_user(**overrides):
    data = dict(id="uid-1", external_id="alice", email=None, password_hash=None,
                role="user", is_active=1)
    data.update(overrides)
    return SimpleNamespace(**data)


def make_request(query_string: str = "") -> Request:
    return Request({"type": "http", "method": "GET", "path": "/",
                    "query_string": query_string.encode(), "headers": []})
