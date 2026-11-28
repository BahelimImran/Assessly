"""Rule-based query router: decides whether a question needs the user's documents (RAG)."""
import pytest

from app.services.query_intension_router.query_router_service import rule_based_router


# --- guards: behaviour that must keep working after the fix ---

@pytest.mark.parametrize("query", ["hi", "Hello there", "hey", "how are you"])
def test_greetings_are_small_talk(query):
    result = rule_based_router(query)
    assert result["route"] == "NO_RAG"
    assert result["reason"] == "small_talk"


def test_arithmetic_is_math():
    assert rule_based_router("what is 12 * 4")["reason"] == "math"


def test_domain_keyword_routes_to_rag():
    result = rule_based_router("What is the wireline depth limit?")
    assert result["route"] == "RAG"
    assert result["reason"] == "domain_keyword"


def test_result_always_has_route_confidence_reason():
    result = rule_based_router("something completely unrelated")
    assert set(result) == {"route", "confidence", "reason"}


# --- known bug: substring match, "hi" matches inside "which" / "this" / "within", "hey" inside "they" ---

@pytest.mark.xfail(strict=True, reason="BUG: substring match routes document questions to small talk "
                                       "(query_router_service.py:23)")
@pytest.mark.parametrize("query", [
    "Which approvals are needed for KYC onboarding?",
    "Is this document signed by the compliance officer?",
    "What must be completed within 30 days?",
    "Do they need a second ID proof?",
])
def test_document_questions_are_not_small_talk(query):
    assert rule_based_router(query)["reason"] != "small_talk"
