"""Recognize degraded tool observations even when an adapter reports ok=True."""

from typing import Any, Optional

from bodywise_shared.runtime.budget import BudgetExhaustedError


_DEGRADED_PREFIXES = ("[TRUNCATED:", "[NOISE:", "[TOOL_ERROR]", "timeout:")


def degraded_observation(result: Any) -> bool:
    if isinstance(result, list):
        return any(degraded_observation(item) for item in result)
    if isinstance(result, dict):
        if result.get("truncated") is True or result.get("ok") is False:
            return True
        content = str(result.get("content") or result.get("page_content") or "")
    else:
        content = str(result or "")
    return content.lstrip().startswith(_DEGRADED_PREFIXES)


__all__ = ["degraded_observation", "retryable_llm_error"]


def _extract_status_code(exc: Exception) -> Optional[int]:
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    response = getattr(exc, "response", None)
    resp_status = getattr(response, "status_code", None)
    if isinstance(resp_status, int):
        return resp_status
    return None


def retryable_llm_error(exc: Exception) -> bool:
    """Classify transient errors eligible for bounded retry.

    Never retries budget exhaustion, authentication/authorization failures,
    or client validation errors (400/401/403/404/409/422).
    """
    if isinstance(exc, BudgetExhaustedError):
        return False
    if isinstance(exc, (PermissionError, TypeError, KeyError)):
        return False

    status_code = _extract_status_code(exc)
    if status_code is not None:
        if status_code in {429, 502, 503, 504}:
            return True
        if 400 <= status_code < 500:
            return False

    cls_name = type(exc).__name__.lower()
    if any(
        non_retryable in cls_name
        for non_retryable in (
            "authentication",
            "permission",
            "badrequest",
            "notfound",
            "unprocessable",
            "validation",
            "invalidhealthinput",
        )
    ):
        return False

    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    if any(
        transient in cls_name
        for transient in ("timeout", "connecterror", "connectionerror", "ratelimit", "internalserver")
    ):
        return True

    message = str(exc).lower()
    if any(token in message for token in (" 400", " 401", " 403", " 404", " 422", "unauthorized", "forbidden", "invalid api key")):
        return False
    return any(
        token in message
        for token in (" 429", " 502", " 503", " 504", "timed out", "timeout", "truncated", "empty model output")
    )
