import logging
import os

from langfuse import Langfuse
from opentelemetry.trace import get_current_span

import app.core.config  # noqa: F401  (loads backend/.env before the keys are read)

logger = logging.getLogger(__name__)

_langfuse = None


class _NoopObservation:
    """Stands in for a Langfuse trace/generation when tracing is disabled."""

    def update(self, **kwargs):
        return self

    def end(self, **kwargs):
        return self


class _NoopLangfuse:
    """Used when Langfuse keys are missing or the client cannot start, so requests never fail on tracing."""

    def trace(self, **kwargs):
        return _NoopObservation()

    def generation(self, **kwargs):
        return _NoopObservation()

    def flush(self):
        pass


def get_langfuse():
    global _langfuse
    if _langfuse:
        return _langfuse

    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    host = os.getenv("LANGFUSE_HOST") or os.getenv("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com"

    if not public_key or not secret_key:
        logger.warning("Langfuse disabled: LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are not set")
        _langfuse = _NoopLangfuse()
        return _langfuse

    try:
        _langfuse = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
    except Exception:
        logger.exception("Langfuse disabled: client failed to start")
        _langfuse = _NoopLangfuse()
    return _langfuse


def get_trace_context():
    """
    Bridge OpenTelemetry → Langfuse
    """
    span = get_current_span()
    ctx = span.get_span_context()

    return {
        "trace_id": format(ctx.trace_id, "032x") if ctx.trace_id else None,
        "span_id": format(ctx.span_id, "016x") if ctx.span_id else None,
    }
