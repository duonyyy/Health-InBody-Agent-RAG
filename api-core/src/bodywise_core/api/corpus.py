"""Public corpus authorization and rate limits; execution is Agent-owned."""
from bodywise_shared.batch_limits import validate_index_batch_limits
from fastapi import APIRouter, Depends
from bodywise_core.api.common import (_check_rate_limit_async, _env_int, _indexing_timeout_seconds,
                        _raise_lane_http_error, get_app_dep)
from bodywise_core.api.schemas import CollectionCreateRequest, DocumentCreateRequest, DocumentsIndexRequest
from bodywise_core.auth.context import CurrentUser, require_corpus_admin
from bodywise_shared.runtime.execution import get_lane, CapacityExceededError, QueueTimeoutError
from bodywise_shared.runtime.budget import RequestBudget, BudgetExhaustedError
from bodywise_core.services.runtime_gateway import call_runtime, AgentOperationError
from fastapi.responses import JSONResponse
router = APIRouter(tags=["corpus"])



async def _forward(operation, data, admin):
    if hasattr(data, "documents"):
        validate_index_batch_limits(data.documents)
    budget = RequestBudget.start(_indexing_timeout_seconds(), max_timeout_seconds=55.0)
    limit = _env_int("INDEXING_RATE_LIMIT_PER_MINUTE", 10, minimum=0, maximum=200)
    check = get_app_dep("_check_rate_limit_async", _check_rate_limit_async)
    await check("indexing", f"admin:{admin.subject}", limit, budget)
    try:
        return await get_lane("indexing").run(
            call_runtime, operation, data.model_dump(),
            deadline_monotonic=budget.deadline_monotonic, budget=budget, pass_cancel_event=False)
    except AgentOperationError as exc:
        payload = {"status": False, "detail": exc.detail}
        if exc.receipt:
            payload["index_status" if operation == "document/create" else "result"] = exc.receipt
        if operation == "data/import":
            payload["success"] = False
        return JSONResponse(payload, status_code=exc.status_code)
    except (CapacityExceededError, QueueTimeoutError, BudgetExhaustedError) as exc:
        _raise_lane_http_error(exc)


@router.post("/collection/create")
async def create_vector_collection(data: CollectionCreateRequest, admin: CurrentUser = Depends(require_corpus_admin)):
    return await _forward("collection/create", data, admin)


@router.post("/document/create")
async def create_document(data: DocumentCreateRequest, admin: CurrentUser = Depends(require_corpus_admin)):
    return await _forward("document/create", data, admin)


@router.post("/documents/index")
async def index_documents(data: DocumentsIndexRequest, admin: CurrentUser = Depends(require_corpus_admin)):
    return await _forward("documents/index", data, admin)


@router.post("/data/import")
async def import_data_endpoint(data: DocumentsIndexRequest, admin: CurrentUser = Depends(require_corpus_admin)):
    return await _forward("data/import", data, admin)
