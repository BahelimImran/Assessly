"""rag_service.generate_answer with retrieval, LLM and RAGAS stubbed."""
import pytest

import app.services.rag_service as rs

FILTERS = {"user_id": "alice", "document_id": "doc-1"}
LLM_ANSWER = "KYC requires two forms of ID."


@pytest.fixture
def pipeline(monkeypatch):
    """Stub every external step; tests override `ragas_evaluation` / `query_rag` as needed."""
    monkeypatch.setattr(rs, "query_rag", lambda q, f: [{"text": "chunk", "source_file": "kyc.pdf"}])
    monkeypatch.setattr(rs, "build_context", lambda chunks: "KYC needs two IDs.")
    monkeypatch.setattr(rs, "create_prompt", lambda q, c: "prompt")
    monkeypatch.setattr(rs, "call_llm", lambda p, fb=None: LLM_ANSWER)
    monkeypatch.setattr(rs, "build_citations", lambda chunks: [{"source_file": "kyc.pdf"}])
    return monkeypatch


def test_no_chunks_returns_not_found(pipeline):
    pipeline.setattr(rs, "query_rag", lambda q, f: [])
    result = rs.generate_answer("What is needed?", filters=FILTERS)
    assert result["not_found"] is True
    assert result["citations"] == []


def test_good_eval_returns_answer_with_citations(pipeline):
    pipeline.setattr(rs, "ragas_evaluation",
                     lambda q, c, a: {"faithfulness": 0.95, "answer_relevancy": 0.9})
    result = rs.generate_answer("What is needed?", filters=FILTERS)
    assert result["answer"].startswith(LLM_ANSWER)
    assert result["citations"] == [{"source_file": "kyc.pdf"}]


@pytest.mark.xfail(strict=True, raises=TypeError,
                   reason="BUG: ragas_evaluation returns None on error and generate_answer does "
                          "eval_result['faithfulness'] (evaluation_ragas.py:47, rag_service.py:912)")
def test_eval_failure_still_returns_answer(pipeline):
    pipeline.setattr(rs, "ragas_evaluation", lambda q, c, a: None)
    result = rs.generate_answer("What is needed?", filters=FILTERS)
    assert result["answer"].startswith(LLM_ANSWER)


@pytest.mark.xfail(strict=True,
                   reason="BUG: '<br>' is appended to the answer but the UI renders plain text "
                          "(rag_service.py:913-922)")
def test_answer_contains_no_html_tags(pipeline):
    pipeline.setattr(rs, "ragas_evaluation",
                     lambda q, c, a: {"faithfulness": 0.95, "answer_relevancy": 0.9})
    result = rs.generate_answer("What is needed?", filters=FILTERS)
    assert "<br>" not in result["answer"]
