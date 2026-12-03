"""Health domain adapter: Core alone supplies owner-checked context/history."""
import hmac
import math
import os
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from pydantic import field_validator
from bodywise_shared.contracts.memory import MemorySnapshot

from .bootstrap import configure_runtime

configure_runtime()

from bodywise_agent.agents import multi_agent_handle
from bodywise_agent.health.tools import check_medical_safety
from bodywise_shared.runtime.execution import get_lane, CapacityExceededError, QueueTimeoutError
from bodywise_shared.runtime.http import close_http_sessions, create_pooled_session
from bodywise_shared.runtime.budget import RequestBudget, BudgetExhaustedError
from bodywise_shared.safety.validation import InvalidHealthInput
from bodywise_agent.rag.search import load_search_snapshot, get_search_stats, verify_runtime_release_sync, validate_lexical_worker_config
from .http_support import current_timeout
from .operations import router as operations_router
from .corpus import router as corpus_router


class HistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(max_length=6000)


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    subject: str = Field(min_length=1, max_length=128)
    history: list[HistoryItem] = Field(default_factory=list, max_length=10)
    context: dict[str, Any] = Field(default_factory=dict)
    conversation_id: str = Field(max_length=128)
    request_id: str = Field(max_length=128)
    timeout_seconds: float = Field(gt=0, le=60, allow_inf_nan=False)

    @field_validator("context")
    @classmethod
    def validate_snapshot(cls, value: dict) -> dict:
        return MemorySnapshot.model_validate(value).model_dump(exclude_unset=True)


def require_core(x_agent_service_key: str = Header(default="")) -> None:
    expected = os.getenv("AGENT_SERVICE_KEY", "").strip()
    if len(expected) < 32:
        raise HTTPException(503, "Agent service authentication is not configured")
    if not hmac.compare_digest(expected.encode(), x_agent_service_key.encode()):
        raise HTTPException(401, "Unauthorized")


@asynccontextmanager
async def lifespan(app):
    if len(os.getenv("AGENT_SERVICE_KEY", "").strip()) < 32:
        raise RuntimeError("AGENT_SERVICE_KEY must contain at least 32 characters")
    validate_lexical_worker_config()
    load_search_snapshot()
    try:
        yield
    finally:
        close_http_sessions()


app = FastAPI(title="BodyWise Health Agent", lifespan=lifespan, docs_url=None,
              redoc_url=None, openapi_url=None)


class BodyLimit:
    """Bound actual streamed bytes, including requests without Content-Length."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        chunks = []
        size = 0
        # Corpus batches have a larger, still bounded public contract.
        max_size = 3 * 1024 * 1024 if scope.get("path") in {
            "/internal/v1/document/create", "/internal/v1/documents/index", "/internal/v1/data/import"
        } else 128 * 1024
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            size += len(message.get("body", b""))
            if size > max_size:
                return await JSONResponse({"detail": "Request too large"}, status_code=413)(scope, receive, send)
            chunks.append(message)
            if not message.get("more_body", False):
                break
        async def replay():
            return chunks.pop(0) if chunks else await receive()
        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)
app.include_router(operations_router, dependencies=[Depends(require_core)])
app.include_router(corpus_router, dependencies=[Depends(require_core)])


@app.middleware("http")
async def timeout_context(request, call_next):
    try:
        timeout = float(request.headers.get("X-Request-Timeout-Seconds", "55"))
        if not math.isfinite(timeout) or not 0 < timeout <= 55:
            raise ValueError()
    except ValueError:
        return JSONResponse({"detail": "Invalid timeout"}, status_code=422)
    token = current_timeout.set(timeout)
    try:
        return await call_next(request)
    finally:
        current_timeout.reset(token)



from bodywise_shared.batch_limits import IndexBatchLimitError

@app.exception_handler(IndexBatchLimitError)
async def invalid_index_batch_handler(request, exc: IndexBatchLimitError):
    return JSONResponse(status_code=422, content={"detail": str(exc), "code": "index_batch_limit"})


@app.get("/health")
def health():
    return {"status": "alive", "service": "health-agent"}


@app.get("/internal/v1/ready", dependencies=[Depends(require_core)])
async def ready():
    stats = get_search_stats()
    if not stats.get("initialized") or not stats.get("physical_collection"):
        raise HTTPException(503, "Corpus not ready")
    budget = RequestBudget.start(2.0, max_timeout_seconds=2.0)
    def dependencies():
        sync = verify_runtime_release_sync()
        embedding = None
        if os.getenv("CUSTOM_EMBEDDING_ENABLED", "true").lower() == "true":
            remaining = budget.remaining_seconds()
            if remaining <= 0:
                return {"synced": False, "embedding": False}
            try:
                with create_pooled_session() as session:
                    response = session.get(
                        os.getenv("CUSTOM_EMBEDDING_API_URL", "http://embedding-api:5000").rstrip("/") + "/health",
                        timeout=remaining, allow_redirects=False)
                    embedding = response.status_code == 200
            except Exception as exc:
                import requests
                if not isinstance(exc, requests.RequestException):
                    raise
                embedding = False
        return {**sync, "embedding": embedding}
    try:
        sync = await get_lane("probe").run(
            dependencies, budget=budget, pass_cancel_event=False,
        )
    except (CapacityExceededError, QueueTimeoutError, BudgetExhaustedError):
        raise HTTPException(503, "Corpus readiness probe unavailable")
    if not sync.get("synced") or sync.get("embedding") is False:
        raise HTTPException(503, "Corpus or embedding dependency unavailable")
    return {"status": "ready", "release_id": stats.get("release_id"),
            "dependencies": {"corpus_release_sync": True, "embedding_api": sync.get("embedding")},
            "llm_provider": "not_checked"}


@app.post("/internal/v1/answer", dependencies=[Depends(require_core)])
async def answer(data: AgentRequest):
    budget = RequestBudget.start(data.timeout_seconds, max_timeout_seconds=55)
    try:
        # Core already does this precheck; keep the service safe when called directly
        # by another trusted worker, even while the normal chat lane is saturated.
        if check_medical_safety(data.question).get("risk_level") == "urgent":
            return multi_agent_handle(data.question, user_id=data.subject)
        return await get_lane("chat").run(
            multi_agent_handle, data.question, user_id=data.subject,
            history=[item.model_dump() for item in data.history], user_profile=data.context,
            conversation_id=data.conversation_id, deadline_monotonic=budget.deadline_monotonic,
            budget=budget,
        )
    except (CapacityExceededError, QueueTimeoutError):
        raise HTTPException(503, "Agent capacity unavailable")
    except BudgetExhaustedError:
        raise HTTPException(504, "Agent deadline exceeded")
    except InvalidHealthInput:
        raise HTTPException(422, "Invalid health input")
