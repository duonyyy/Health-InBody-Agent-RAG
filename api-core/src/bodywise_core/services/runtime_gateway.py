"""Typed Core proxies. Only the Agent process loads providers/retrieval/indexing."""
import time
from typing import Optional

import requests
from fastapi import HTTPException
from bodywise_shared.runtime.http import create_pooled_session
import os

ALLOWED_OPERATIONS = {
    "search", "summarize", "tools/bmi", "tools/pbf", "tools/visceral-fat",
    "tools/nutrition", "tools/training", "collection/create", "document/create",
    "documents/index", "data/import",
}
WRITE_OPERATIONS = {"collection/create", "document/create", "documents/index", "data/import"}


class AgentOperationError(HTTPException):
    def __init__(self, status_code, detail, receipt=None):
        super().__init__(status_code, detail)
        self.receipt = receipt


def _safe_receipt(payload):
    """Expose counters/status only, without upstream error strings or record text."""
    if not isinstance(payload, dict):
        return None
    receipt = payload.get("index_status") or payload.get("result")
    if not isinstance(receipt, dict):
        return None
    result = {}
    for key in ("ok", "status", "partial_write", "attempted_points", "committed_points", "failed_points",
                "unconfirmed_points", "attempted_documents", "committed_documents", "failed_documents", "indexed"):
        value = receipt.get(key)
        if key == "status" and isinstance(value, str) and value in {"failed", "partial", "committed", "unconfirmed"}:
            result[key] = value
        elif key in {"ok", "partial_write"} and isinstance(value, bool):
            result[key] = value
        elif key not in {"status", "ok", "partial_write"} and isinstance(value, int) and value >= 0:
            result[key] = value
    return result or None


def call_runtime(operation: str, payload: dict, *, deadline_monotonic: Optional[float] = None,
                 timeout: float = 55.0) -> dict:
    if operation not in ALLOWED_OPERATIONS:
        raise ValueError("Unknown Agent operation")
    remaining = min(float(timeout), deadline_monotonic - time.monotonic()) if deadline_monotonic else float(timeout)
    key = os.getenv("AGENT_SERVICE_KEY", "").strip()
    if len(key) < 32:
        raise HTTPException(503, "Dịch vụ trợ lý chưa được cấu hình.")
    if remaining <= 0:
        raise HTTPException(504, "Hết thời gian xử lý.")
    try:
        with create_pooled_session() as session:
            response = session.post(
                os.getenv("AGENT_SERVICE_URL", "http://health-agent:8100").rstrip("/")
                + "/internal/v1/" + operation,
                headers={"X-Agent-Service-Key": key, "X-Request-Timeout-Seconds": str(min(55.0, remaining))},
                json=payload, timeout=remaining, allow_redirects=False,
            )
            if response.status_code != 200:
                # Never echo upstream request/traceback/credentials. Preserve an
                # honest failure code; a write timeout has an UNKNOWN outcome.
                code = response.status_code if response.status_code in {409, 413, 422, 502, 503, 504} else 502
                detail = "Dịch vụ xử lý yêu cầu không thành công."
                if operation in WRITE_OPERATIONS:
                    detail += " Hãy kiểm tra trạng thái collection trước khi thử ghi lại."
                try:
                    receipt = _safe_receipt(response.json()) if operation in WRITE_OPERATIONS else None
                except ValueError:
                    receipt = None
                raise AgentOperationError(code, detail, receipt=receipt)
            result = response.json()
        if not isinstance(result, dict):
            raise ValueError("Invalid runtime contract")
        required = {"search": "results", "summarize": "summary"}.get(operation)
        if required and required not in result:
            raise ValueError("Invalid runtime contract")
        if operation == "search" and not isinstance(result["results"], list):
            raise ValueError("Invalid search contract")
        if operation == "summarize" and not isinstance(result["summary"], str):
            raise ValueError("Invalid summary contract")
        if operation in WRITE_OPERATIONS and result.get("status") is not True:
            raise AgentOperationError(502, "Dịch vụ chưa xác nhận kết quả ghi.", _safe_receipt(result))
        if operation in WRITE_OPERATIONS - {"collection/create"}:
            receipt = result.get("index_status" if operation == "document/create" else "result")
            if not isinstance(receipt, dict) or receipt.get("ok") is not True:
                raise AgentOperationError(502, "Dịch vụ chưa xác nhận kết quả ghi.", _safe_receipt(result))
        if "error" in result:
            raise AgentOperationError(502, "Dịch vụ xử lý yêu cầu không thành công.")
        return result
    except requests.Timeout as exc:
        detail = "Hết thời gian chờ dịch vụ trợ lý."
        if operation in WRITE_OPERATIONS:
            detail += " Chưa xác định kết quả ghi; kiểm tra collection trước khi thử lại."
        raise HTTPException(504, detail) from exc
    except (requests.RequestException, ValueError) as exc:
        detail = "Không kết nối được dịch vụ trợ lý."
        if operation in WRITE_OPERATIONS:
            detail += " Chưa xác định kết quả ghi; kiểm tra collection trước khi thử lại."
        raise HTTPException(502, detail) from exc


def hybrid_search(query: str, limit=5, use_rerank=True, *, timeout=20, deadline_monotonic=None, **kwargs):
    return call_runtime("search", {"query": query, "limit": limit, "use_rerank": use_rerank},
                        timeout=timeout, deadline_monotonic=deadline_monotonic)["results"]


def summarize_text(text: str, *, timeout=40, deadline_monotonic=None, **kwargs):
    return call_runtime("summarize", {"text": text, "report_mode": False}, timeout=timeout,
                        deadline_monotonic=deadline_monotonic)["summary"]


def summarize_health_report(text: str, *, timeout=40, deadline_monotonic=None, **kwargs):
    return call_runtime("summarize", {"text": text, "report_mode": True}, timeout=timeout,
                        deadline_monotonic=deadline_monotonic)["summary"]
