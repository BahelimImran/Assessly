import json
import logging
from app.services.model_client import post_json_with_retry
from app.core.config import *
from app.services.model_client import ModelCallError, ModelCallTimeout, post_json_with_retry
import re


def llm_router(query: str) -> dict | None:
    """Returns {"route", "confidence", "reason"} from the model, or None if the call or parsing fails."""
    logger = logging.getLogger(__name__)

    prompt = f"""
        You are a classifier for a wireline oilfield AI system.

        Classify:
        - RAG → needs oilfield/wireline/job/procedure knowledge
        - NO_RAG → math, general knowledge, greetings, writing

        Return JSON:
        {{
        "route": "RAG" or "NO_RAG",
        "confidence": 0-1,
        "reason": "short reason"
        }}

        Query: {query}
        """
    try:
        logger.info("Query intension find LLM inference started", extra={"prompt_length": len(prompt)})
        final_prompt = "" + prompt
        data = post_json_with_retry(
            f"{OLLAMA_BASE_URL}/api/generate",
            {
                "model": QUERY_ROUTER_LLM_MODEL,
                "prompt": final_prompt,
                "keep_alive":0 ,
                "stream": False,
                "options": {
                    "temperature": 0.0,
                    "num_ctx": 8096,
                    "num_predict": 850
                }
            },
            timeout=LLM_REQUEST_TIMEOUT_SECONDS,
            request_name="ollama_generation"
        )


        result = parse_llm_json(data['response'])
        # result = json.loads(data['response'])
        logger.info("Query intension find LLM inference completed")
        
        return result #.get("response", "").strip()
        
    except ModelCallTimeout:
        logger.warning("Router LLM call timed out")
        return None
    except ModelCallError as e:
        logger.warning("Router LLM call failed", extra={"error": str(e)})
        return None
    except Exception:
        logger.exception("Unexpected router LLM error")
        return None

def parse_llm_json(raw: str):
    # Remove markdown wrapper
    cleaned = re.sub(r"```json|```", "", raw).strip()
    
    # Load JSON
    return json.loads(cleaned)