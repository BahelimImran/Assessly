# qa-api-tests: patterns

## 1. Patch the name where it is used

`from x import f` copies the name into the importing module, so patching `x.f` does nothing for code that already imported it. Patch the **using** module instead:

```python
import app.services.query_intension_router.hybrid_router as hr

def test_llm_error_string_falls_back(monkeypatch):
    monkeypatch.setattr(hr, "llm_router", lambda q: "model unavailable")
    assert hr.hybrid_router("explain section 4")["route"] == "RAG"
```

## 2. Fake DB session (no Postgres)

Use this for services that do `with session_scope() as session:`.

```python
def test_duplicate_username_rejected(monkeypatch, fake_session_scope):
    existing = SimpleNamespace(id="u1", external_id="alice", password_hash="x", ...)
    monkeypatch.setattr(auth_service, "session_scope", fake_session_scope(scalar=existing))
    with pytest.raises(HTTPException) as e:
        auth_service.register_user("alice", "password123")
    assert e.value.status_code == 409
```

The `fake_session_scope(scalar=...)` fixture in `conftest.py` returns a context manager whose session has `scalar()` return the given object, plus `add()` and `flush()` that record what was added.

## 3. API tests with dependency overrides

```python
def test_user_cannot_read_other_users_job(client, as_user, monkeypatch):
    async def fake_get_job(job_id):
        return {"job_id": job_id, "user_id": "alice", "status": "completed"}
    monkeypatch.setattr(query_api, "get_query_job", fake_get_job)

    as_user("bob")  # overrides auth dependencies for this test
    r = client.get("/query/jobs/j1")
    assert r.status_code == 403
```

`as_user(user_id, role="user")` sets `app.dependency_overrides` for `get_current_principal`, `allow_guest_query_only`, `require_user` and `require_admin`. The `client` fixture clears the overrides after each test.

## 4. Async functions without pytest-asyncio

```python
def test_query_param_token_rejected():
    with pytest.raises(HTTPException) as e:
        asyncio.run(get_current_principal(request=make_request("access_token=abc"), credentials=None))
    assert e.value.status_code == 401
```

## 5. Stubbing LLM and eval outputs

Cover every shape the caller may receive:

| Case | Stub returns |
|---|---|
| Success | `{"route": "RAG", "confidence": 0.9, "reason": "..."}` |
| Model call failed (`llm_router` returns this) | `None` |
| Legacy error string | `"The local AI model is temporarily unavailable."` |
| Eval failed | `None` |
| Malformed JSON | Raise `json.JSONDecodeError` from the parse step |
| Timeout | Raise `ModelCallTimeout` |

## 6. Known-bug marker

```python
@pytest.mark.xfail(strict=True, reason="BUG: 'hi' substring matches 'which' (query_router_service.py:23)")
def test_question_containing_which_is_not_small_talk(): ...
```

When the bug is fixed, the test XPASSes, strict mode fails the run, and you delete the marker.

## 7. Integration tests (optional, real services)

```python
pytestmark = pytest.mark.integration  # skipped unless run with: pytest -m integration
```

Use unique ids (`uuid4`) for every record you create, and delete them in a fixture's teardown.
