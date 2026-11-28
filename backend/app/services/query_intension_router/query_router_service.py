import re
import logging

logger = logging.getLogger(__name__)

# Small talk = the whole message is a greeting ("hi", "Hello there!", "hey, how are you?").
# Matching is on whole words of the full message, so "which" / "they" / "hi, what does
# section 3 say?" are not small talk.
GREETINGS = {"hi", "hello", "hey"}
GREETING_FILLERS = {"there", "all", "everyone", "team"}
CHIT_CHAT = {"how are you", "how are you doing"}
MATH_PATTERN = r"\b\d+(\.\d+)?\s*[\+\-\*/]\s*\d+(\.\d+)?\b"

GENERAL_KNOWLEDGE = [
    "what is", "who is", "define", "physics", "math", "ohm"
]

DOMAIN_KEYWORDS = [
    "wireline", "toolstring", "perforation", "well",
    "logging", "cable", "depth", "pressure",
    "completion", "slickline"
]


def _is_small_talk(q: str) -> bool:
    words = re.findall(r"\w+", q)
    if " ".join(words) in CHIT_CHAT:
        return True
    if not words or words[0] not in GREETINGS:
        return False
    rest = " ".join(w for w in words[1:] if w not in GREETINGS and w not in GREETING_FILLERS)
    return rest == "" or rest in CHIT_CHAT


def rule_based_router(query: str):
    q = query.lower()

    if _is_small_talk(q):
        return {"route": "NO_RAG", "confidence": 0.9, "reason": "small_talk"}

    if re.search(MATH_PATTERN, q):
        return {"route": "NO_RAG", "confidence": 0.95, "reason": "math"}

    if any(w in q for w in DOMAIN_KEYWORDS):
        return {"route": "RAG", "confidence": 0.85, "reason": "domain_keyword"}

    if any(w in q for w in GENERAL_KNOWLEDGE):
        return {"route": "NO_RAG", "confidence": 0.7, "reason": "general_knowledge"}

    return {"route": "UNKNOWN", "confidence": 0.5, "reason": "uncertain"}