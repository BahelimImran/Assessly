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


@pytest.mark.xfail(strict=True, raises=TypeError,
                   reason="BUG: llm_router returns an error string on timeout/failure and "
                          "hybrid_router does llm['confidence'] (llm_router.py:55-62, hybrid_router.py:14)")
@pytest.mark.parametrize("error_text", [
    "The local AI model took too long to respond. Please try with a shorter question or smaller document context.",
    "The local AI model is temporarily unavailable. Please try again.",
])
def test_llm_router_failure_falls_back_to_rag(monkeypatch, error_text):
    monkeypatch.setattr(hr, "llm_router", lambda q: error_text)
    assert hr.hybrid_router("explain clause 7.2")["route"] == "RAG"
