from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any

from pydantic import BaseModel, ValidationError

from kiu.domain.models.tool_result import ToolResult, ToolStatus

logger = logging.getLogger(__name__)

# Compilado una sola vez a nivel de modulo (SEC-5: evitar recompilacion por llamada).
_INJECTION_PATTERN = re.compile(
    r"(SYSTEM:|HUMAN:|ASSISTANT:|<\|im_start\|>)", re.IGNORECASE
)
MAX_RESULT_CHARS = 8_000


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def sanitize(text: str) -> str:
    """Elimina marcadores de prompt-injection conocidos y limita la longitud."""
    cleaned = _INJECTION_PATTERN.sub("[REDACTED]", text)
    if len(cleaned) > MAX_RESULT_CHARS:
        cleaned = cleaned[:MAX_RESULT_CHARS] + "\n[...output truncated for safety]"
    return cleaned


def validate_input[T: BaseModel](model: type[T], raw: dict[str, Any]) -> tuple[T | None, ToolResult | None]:
    """Validate *raw* against *model*. Returns (instance, None) or (None, error result)."""
    cid = new_correlation_id()
    try:
        return model(**raw), None
    except ValidationError as exc:
        messages = "; ".join(f"{e['loc']}: {e['msg']}" for e in exc.errors())
        return None, ToolResult.error(ToolStatus.VALIDATION_ERROR, messages, cid)


def timed(func):  # type: ignore[no-untyped-def]
    """Decorator that injects latency_ms into the JSON ToolResult string.

    Apply this BEFORE @tool so it wraps the raw Python function, not the
    Strands ToolUse wrapper.
    Usage:
        @tool
        @timed
        def my_tool(...) -> str: ...
    """

    def wrapper(*args: Any, **kwargs: Any) -> str:
        import json as _json

        start = time.perf_counter()
        raw: str = func(*args, **kwargs)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        try:
            data = _json.loads(raw)
            data["latency_ms"] = elapsed
            return _json.dumps(data)
        except Exception:
            return raw  # if parsing fails, return the original string unchanged

    # Preserve the original function's metadata so @tool can read the docstring/signature.
    wrapper.__name__ = func.__name__  # type: ignore[attr-defined]
    wrapper.__doc__ = func.__doc__  # type: ignore[attr-defined]
    wrapper.__annotations__ = func.__annotations__  # type: ignore[attr-defined]
    return wrapper
