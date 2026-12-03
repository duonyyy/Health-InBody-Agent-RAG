"""Internal HTTP execution helpers; public identity and rate limits belong to Core."""
from contextvars import ContextVar
from fastapi import HTTPException
from bodywise_shared.runtime.execution import CapacityExceededError, QueueTimeoutError
from bodywise_shared.runtime.budget import BudgetExhaustedError

current_timeout = ContextVar("agent_http_timeout", default=55.0)


def _indexing_timeout_seconds():
    return current_timeout.get()


def _raise_lane_http_error(exc):
    if isinstance(exc, BudgetExhaustedError):
        raise HTTPException(504, "Hết thời gian xử lý.") from exc
    if isinstance(exc, (CapacityExceededError, QueueTimeoutError)):
        raise HTTPException(503, "Dịch vụ đang bận.") from exc
    raise exc
