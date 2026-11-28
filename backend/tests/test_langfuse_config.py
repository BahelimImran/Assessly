"""Langfuse client: keys come from env, and tracing degrades to a no-op instead of crashing."""
import pathlib

import pytest

import app.core.langfuse as lf

LANGFUSE_FILE = pathlib.Path(lf.__file__)


@pytest.fixture
def fresh_client(monkeypatch):
    """Clear the cached client (conftest installs a fake one) so get_langfuse() builds a new one."""
    monkeypatch.setattr(lf, "_langfuse", None)
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST", "LANGFUSE_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_no_langfuse_keys_in_source():
    source = LANGFUSE_FILE.read_text(encoding="utf-8")
    assert "sk-lf-" not in source
    assert "pk-lf-" not in source


def test_missing_keys_give_noop_client_that_does_not_crash(fresh_client):
    def must_not_construct(**kwargs):
        raise AssertionError("Langfuse must not be constructed without keys")

    fresh_client.setattr(lf, "Langfuse", must_not_construct)
    client = lf.get_langfuse()

    # Same calls the API middleware, ingest worker and vision service make.
    client.trace(name="x").update(output={"ok": True})
    client.generation(name="y").end(output="done")


def test_keys_and_host_are_read_from_env(fresh_client):
    captured = {}
    fresh_client.setattr(lf, "Langfuse", lambda **kw: captured.update(kw) or "client")
    fresh_client.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    fresh_client.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    fresh_client.setenv("LANGFUSE_BASE_URL", "https://langfuse.example")

    assert lf.get_langfuse() == "client"
    assert captured == {"public_key": "pk-test", "secret_key": "sk-test", "host": "https://langfuse.example"}


def test_client_start_failure_degrades_to_noop(fresh_client):
    def boom(**kwargs):
        raise RuntimeError("bad config")

    fresh_client.setattr(lf, "Langfuse", boom)
    fresh_client.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    fresh_client.setenv("LANGFUSE_SECRET_KEY", "sk-test")

    lf.get_langfuse().trace(name="x").update(level="ERROR")
