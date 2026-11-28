import logging
import math

from app.services.query_intension_router.query_router_service import rule_based_router
from app.services.query_intension_router.llm_router import llm_router

logger = logging.getLogger(__name__)

FALLBACK = {"route": "RAG", "confidence": 0.5, "reason": "fallback_default"}


def _is_valid_route(result) -> bool:
    if not isinstance(result, dict) or result.get("route") not in ("RAG", "NO_RAG"):
        return False
    conf = result.get("confidence")
    if not isinstance(conf, (int, float)) or isinstance(conf, bool):
        return False
    # json.loads accepts bare NaN/Infinity, and "nan < 0.6" is False, so check the range explicitly.
    return math.isfinite(conf) and 0 <= conf <= 1


def hybrid_router(query: str):
    rule = rule_based_router(query)

    if rule["confidence"] >= 0.8:
        return rule

    llm = llm_router(query)

    # The router model can fail, time out or return malformed JSON: search the documents.
    if not _is_valid_route(llm):
        logger.warning("Router LLM returned no usable result; falling back to RAG")
        return dict(FALLBACK)

    if llm["confidence"] < 0.6:
        return dict(FALLBACK)

    return {"route": llm["route"], "confidence": llm["confidence"], "reason": llm.get("reason", "llm")}
