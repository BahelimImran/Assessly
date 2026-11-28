"""Hybrid router: rule-based first, LLM router when the rules are unsure."""
import pytest

import app.services.query_intension_router.hybrid_router as hr


def _llm_must_not_be_called(query):
    raise AssertionError("llm_router should not be called for confident rule matches")


def test_confident_rule_skips_llm(monkeypatch):
    monkeypatch.setattr(hr, "llm_router", _llm_must_not_be_called)
    assert hr.hybrid_router("hello")["reason"] == "small_talk"


def test_confident_llm_result_is_used(monkeypatch):
    monkeypatch.setattr(hr, "llm_router",
                        lambda q: {"route": "NO_RAG", "confidence": 0.9, "reason": "writing task"})
    assert hr.hybrid_router("draft a polite email")["route"] == "NO_RAG"


def test_low_confidence_llm_falls_back_to_rag(monkeypatch):
    monkeypatch.setattr(hr, "llm_router",
                        lambda q: {"route": "NO_RAG", "confidence": 0.3, "reason": "unsure"})
    result = hr.hybrid_router("explain clause 7.2")
    assert result["route"] == "RAG"
    assert result["reason"] == "fallback_default"


# --- regression: llm_router returned error strings and hybrid_router crashed on llm["confidence"] ---

@pytest.mark.parametrize("llm_result", [
    None,                                                      # current failure value
    "The local AI model is temporarily unavailable.",          # old error-string shape
    {"route": "RAG"},                                          # missing confidence
    {"route": "MAYBE", "confidence": 0.9, "reason": "?"},      # unknown route
    {"route": "NO_RAG", "confidence": "high", "reason": "?"},  # non-numeric confidence
    ["RAG"],                                                   # JSON that isn't an object
    {"route": "NO_RAG", "confidence": float("nan"), "reason": "?"},  # json.loads reads bare NaN
    {"route": "NO_RAG", "confidence": float("inf"), "reason": "?"},  # json.loads reads Infinity
    {"route": "NO_RAG", "confidence": 7, "reason": "?"},             # outside 0..1
    {"route": "NO_RAG", "confidence": -0.9, "reason": "?"},          # outside 0..1
])
def test_unusable_llm_result_falls_back_to_rag(monkeypatch, llm_result):
    monkeypatch.setattr(hr, "llm_router", lambda q: llm_result)
    result = hr.hybrid_router("explain clause 7.2")
    assert result == {"route": "RAG", "confidence": 0.5, "reason": "fallback_default"}


def test_llm_router_returns_none_when_model_fails(monkeypatch):
    import app.services.query_intension_router.llm_router as lr

    def fail(*args, **kwargs):
        raise lr.ModelCallError("ollama down")

    monkeypatch.setattr(lr, "post_json_with_retry", fail)
    assert lr.llm_router("explain clause 7.2") is None


def test_llm_router_returns_none_on_timeout(monkeypatch):
    import app.services.query_intension_router.llm_router as lr

    def slow(*args, **kwargs):
        raise lr.ModelCallTimeout("too slow")

    monkeypatch.setattr(lr, "post_json_with_retry", slow)
    assert lr.llm_router("explain clause 7.2") is None


def test_llm_router_returns_none_on_malformed_json(monkeypatch):
    import app.services.query_intension_router.llm_router as lr

    monkeypatch.setattr(lr, "post_json_with_retry", lambda *a, **k: {"response": "not json"})
    assert lr.llm_router("explain clause 7.2") is None
