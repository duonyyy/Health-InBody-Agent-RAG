"""FastAPI entrypoint cho Health/InBody Agent RAG backend."""

from contextlib import asynccontextmanager
import logging
import os
import time
from typing import Any, Callable, Optional

from bodywise_core.jobs.tasks import get_task_result as AsyncResult

from fastapi import Depends, FastAPI, Request
from fastapi.params import Depends as DependsClass
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text as sql_text

from bodywise_shared.contracts.agent import get_multi_agent_summary
from bodywise_core.api.auth import router as auth_router
from bodywise_core.api.chat import (
    agent_answer,
    agent_tools,
    complete,
    get_response,
    router as chat_router,
)
from bodywise_core.api.common import (
    DEFAULT_INDEX_MAX_BATCH_CHARS,
    DEFAULT_INDEX_MAX_BATCH_DOCS,
    DEFAULT_SEARCH_MAX_QUERY_CHARS,
    DEFAULT_SUMMARIZE_MAX_TEXT_CHARS,
    POLLING_INTERVAL,
    TASK_TIMEOUT,
    _allow_public_expensive_endpoints,
    _celery_queue_expires_seconds,
    _chat_timeout_seconds,
    _check_rate_limit_async,
    _env_float,
    _env_int,
    _health_probe_timeout_seconds,
    _indexing_timeout_seconds,
    _raise_lane_http_error,
    _resolve_expensive_caller,
    _search_timeout_seconds,
    _summarize_timeout_seconds,
    _task_poll_timeout_seconds,
    get_app_dep,
)
from bodywise_core.api.dependencies import get_readiness_reporter
from bodywise_core.api.corpus import (
    create_document,
    create_vector_collection,
    import_data_endpoint,
    index_documents,
    router as corpus_router,
)
from bodywise_core.api.health_tools import (
    bmi_endpoint,
    nutrition_endpoint,
    pbf_endpoint,
    router as health_tools_router,
    safety_endpoint,
    training_endpoint,
    visceral_fat_endpoint,
)
from bodywise_core.api.inbody_ocr import router as inbody_ocr_router
from bodywise_core.api.memory import router as memory_router
from bodywise_core.api.personalization import router as personalization_router
from bodywise_core.api.schemas import (
    AgentRequest,
    BmiRequest,
    CollectionCreateRequest,
    CompleteRequest,
    DocumentCreateRequest,
    DocumentsIndexRequest,
    HistoryTurn,
    InBodyMeasurementRequest,
    NutritionRequest,
    PbfRequest,
    SafetyRequest,
    SearchRequest,
    SummaryRequest,
    TrainingRequest,
    UserProfileRequest,
    VisceralFatRequest,
)
from bodywise_core.api.search import (
    router as search_router,
    search_endpoint,
    summarize_endpoint,
)
from bodywise_core.api.users import (
    create_user_measurement,
    router as users_router,
    update_user_profile,
    user_measurements,
    user_personalization_context,
    user_profile,
)
from bodywise_shared.runtime.cache import cache_health_check, get_redis_client
from bodywise_shared.runtime.execution import CapacityExceededError, QueueTimeoutError, get_lane
from bodywise_core.runtime.rate_limit import enforce_rate_limit
from bodywise_shared.logging import setup_logging
from bodywise_shared.runtime.budget import (
    BudgetExhaustedError,
    RequestBudget,
    remaining_for_call,
)
from bodywise_shared.safety.validation import InvalidHealthInput
from bodywise_core.jobs.tasks import llm_handle_message
from bodywise_core.services.runtime_gateway import summarize_health_report, summarize_text, hybrid_search
from bodywise_core.memory import store as memory_store
from bodywise_core.memory.chat import run_chat
from bodywise_core.persistence.database import engine as database_engine
from bodywise_core.api.security_middleware import ContentLengthLimitMiddleware, SecurityHeadersMiddleware


setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Core owns no lexical index and loads no AI provider on startup."""
    yield
    from bodywise_shared.runtime.http import close_http_sessions

    close_http_sessions()


app = FastAPI(
    title="Health/InBody Agent RAG Backend",
    version="1.0.0-beta",
    description=(
        "Backend API cho chatbot Health/InBody RAG: chat, health tools, "
        "hybrid search, indexing và summarization."
    ),
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ContentLengthLimitMiddleware)

_cors_origins = [value.strip() for value in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",") if value.strip()]
if os.getenv("AUTH_MODE", "production").strip().lower() == "development" and not _cors_origins:
    _cors_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Dev-User-Id"],
)

# Mount all domain sub-routers
app.include_router(personalization_router)
app.include_router(auth_router)
if os.getenv("FEATURE_OCR_UPLOAD", "false").strip().lower() in {"1", "true", "yes", "on"}:
    app.include_router(inbody_ocr_router)
app.include_router(memory_router)
app.include_router(chat_router)
app.include_router(health_tools_router)
app.include_router(search_router)
app.include_router(corpus_router)
app.include_router(users_router)


@app.exception_handler(InvalidHealthInput)
async def invalid_health_input_handler(request: Request, exc: InvalidHealthInput) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc), "code": "invalid_health_input"})



from bodywise_shared.batch_limits import IndexBatchLimitError

@app.exception_handler(IndexBatchLimitError)
async def invalid_index_batch_handler(request, exc: IndexBatchLimitError):
    return JSONResponse(status_code=422, content={"detail": str(exc), "code": "index_batch_limit"})


@app.get("/")
async def root():
    return {
        "service": "Health/InBody Agent RAG Backend",
        "status": "ok",
        "docs": "/docs",
    }


def _health_report() -> dict:
    return {
        "status": "healthy",
        "service": "Health/InBody Agent RAG Backend",
        "cache": cache_health_check(),
        "agent_execution": "remote",

        "agent": get_multi_agent_summary(),
    }


@app.get("/health")
async def health():
    budget = RequestBudget.start(_health_probe_timeout_seconds(), max_timeout_seconds=10.0)
    try:
        return await get_lane("probe").run(
            _health_report,
            budget=budget,
            pass_cancel_event=False,
        )
    except (CapacityExceededError, QueueTimeoutError, BudgetExhaustedError):
        return {
            "status": "healthy",
            "service": "Health/InBody Agent RAG Backend",
            "cache": {"backend": "probe_skipped"},
            "agent_execution": "remote",

            "agent": get_multi_agent_summary(),
        }


def _readiness_report(deadline_monotonic: Optional[float] = None) -> dict:
    """Probe core dependencies without returning credentials or health records."""
    import requests

    effective_deadline = (
        time.monotonic() + _health_probe_timeout_seconds()
        if deadline_monotonic is None
        else float(deadline_monotonic)
    )
    dependencies = {"postgres": False, "auth_schema": False, "chat_task_schema": False, "valkey": False}
    try:
        if remaining_for_call(effective_deadline, 2.0) is not None:
            with database_engine.connect() as connection:
                connection.execute(sql_text("SELECT 1"))
                dependencies["postgres"] = True
                connection.execute(sql_text("SELECT id, user_id, token_hash, expires_at, revoked, created_at, updated_at FROM auth_refresh_tokens WHERE 1=0"))
                dependencies["auth_schema"] = True
                connection.execute(sql_text("SELECT id, user_id, status, result_payload, created_at, updated_at, expires_at FROM chat_tasks WHERE 1=0"))
                dependencies["chat_task_schema"] = True
    except Exception as exc:
        logger.warning("Readiness PostgreSQL probe failed (%s)", type(exc).__name__)
    try:
        if remaining_for_call(effective_deadline, 1.5) is not None:
            redis_client = get_redis_client()
            dependencies["valkey"] = bool(redis_client and redis_client.ping())
    except Exception as exc:
        logger.warning("Readiness Valkey probe failed (%s)", type(exc).__name__)
    dependencies["agent_service"] = False
    key = os.getenv("AGENT_SERVICE_KEY", "").strip()
    timeout = remaining_for_call(effective_deadline, 2.0, min_timeout=0.1)
    if timeout is not None and len(key) >= 32:
        try:
            with requests.Session() as session:
                session.trust_env = False
                response = session.get(
                    os.getenv("AGENT_SERVICE_URL", "http://health-agent:8100").rstrip("/") + "/internal/v1/ready",
                    headers={"X-Agent-Service-Key": key}, timeout=timeout, allow_redirects=False)
                dependencies["agent_service"] = response.status_code == 200
        except requests.RequestException as exc:
            logger.warning("Readiness Agent probe failed (%s)", type(exc).__name__)
    # Core only probes what it owns. Agent readiness owns corpus/embedding checks.
    return {"status": "ready" if all(value is not False for value in dependencies.values()) else "degraded",
            "dependencies": dependencies, "agent_execution": "remote", "llm_provider": "not_checked"}



@app.get("/health/ready")
async def readiness(report_fn: Any = Depends(get_readiness_reporter)):
    if isinstance(report_fn, DependsClass):
        report_fn = get_readiness_reporter()
    budget = RequestBudget.start(_health_probe_timeout_seconds(), max_timeout_seconds=10.0)
    try:
        result = await get_lane("probe").run(
            report_fn,
            deadline_monotonic=budget.deadline_monotonic,
            budget=budget,
            pass_cancel_event=False,
        )
    except (CapacityExceededError, QueueTimeoutError, BudgetExhaustedError):
        result = {
            "status": "degraded",
            "dependencies": {"postgres": False, "valkey": False, "agent_service": False},
            "llm_provider": "not_checked",
        }
    return JSONResponse(result, status_code=200 if result["status"] == "ready" else 503)


# Re-exports for backwards compatibility with tests and callers
__all__ = [
    "app",
    "HistoryTurn",
    "CompleteRequest",
    "AgentRequest",
    "SearchRequest",
    "CollectionCreateRequest",
    "DocumentCreateRequest",
    "DocumentsIndexRequest",
    "SummaryRequest",
    "BmiRequest",
    "PbfRequest",
    "VisceralFatRequest",
    "NutritionRequest",
    "TrainingRequest",
    "SafetyRequest",
    "UserProfileRequest",
    "InBodyMeasurementRequest",
    "root",
    "health",
    "readiness",
    "complete",
    "get_response",
    "agent_answer",
    "agent_tools",
    "search_endpoint",
    "summarize_endpoint",
    "create_vector_collection",
    "create_document",
    "index_documents",
    "import_data_endpoint",
    "bmi_endpoint",
    "pbf_endpoint",
    "visceral_fat_endpoint",
    "nutrition_endpoint",
    "training_endpoint",
    "safety_endpoint",
    "user_profile",
    "update_user_profile",
    "user_measurements",
    "create_user_measurement",
    "user_personalization_context",
    "TASK_TIMEOUT",
    "POLLING_INTERVAL",
    "DEFAULT_SEARCH_MAX_QUERY_CHARS",
    "DEFAULT_SUMMARIZE_MAX_TEXT_CHARS",
    "DEFAULT_INDEX_MAX_BATCH_DOCS",
    "DEFAULT_INDEX_MAX_BATCH_CHARS",
    "_env_float",
    "_env_int",
    "_chat_timeout_seconds",
    "_search_timeout_seconds",
    "_summarize_timeout_seconds",
    "_indexing_timeout_seconds",
    "_health_probe_timeout_seconds",
    "_task_poll_timeout_seconds",
    "_celery_queue_expires_seconds",
    "_allow_public_expensive_endpoints",
    "_resolve_expensive_caller",
    "_check_rate_limit_async",
    "_raise_lane_http_error",
    "run_chat",
    "memory_store",
    "llm_handle_message",
    "hybrid_search",
    "summarize_text",
    "summarize_health_report",
    "enforce_rate_limit",
    "AsyncResult",
]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("bodywise_core.api.app:app", host="0.0.0.0", port=8000, workers=1, log_level="info")
