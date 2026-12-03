"""Core transport fails closed on timeout, partial writes and malformed contracts."""
import json
import pytest
import requests
from fastapi import HTTPException
from bodywise_core.services import runtime_gateway as gateway


def transport(monkeypatch, status=200, body=None, error=None):
    calls = []
    class Session:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def post(self, *args, **kwargs):
            calls.append(kwargs)
            if error:
                raise error
            result = requests.Response()
            result.status_code = status
            result._content = json.dumps(body).encode()
            return result
    monkeypatch.setenv("AGENT_SERVICE_KEY", "synthetic-contract-key-123456789012345678")
    monkeypatch.setattr(gateway, "create_pooled_session", Session)
    return calls


def test_write_timeout_has_unknown_outcome_and_no_retry(monkeypatch):
    calls = transport(monkeypatch, error=requests.Timeout("private upstream body"))
    with pytest.raises(HTTPException) as error:
        gateway.call_runtime("documents/index", {})
    assert error.value.status_code == 504
    assert "Chưa xác định kết quả ghi" in error.value.detail
    assert "private" not in error.value.detail
    assert len(calls) == 1
    assert calls[0]["allow_redirects"] is False


def test_partial_write_preserves_counters_without_upstream_records(monkeypatch):
    transport(monkeypatch, 502, {"result": {"ok": False, "status": "partial", "committed_points": 2,
        "failed_points": 1, "errors": ["private patient record"], "content": "private health record"}})
    with pytest.raises(gateway.AgentOperationError) as error:
        gateway.call_runtime("documents/index", {})
    assert error.value.status_code == 502
    assert error.value.receipt["committed_points"] == 2
    assert "private" not in str(error.value.receipt)


@pytest.mark.parametrize("operation,payload", [
    ("search", {"results": {}}), ("summarize", {"summary": []}),
    ("documents/index", {"status": True, "result": {"ok": False}}),
    ("documents/index", {"status": True}),
])
def test_malformed_success_cannot_escape_as_http_200(monkeypatch, operation, payload):
    transport(monkeypatch, body=payload)
    with pytest.raises(HTTPException) as error:
        gateway.call_runtime(operation, {})
    assert error.value.status_code == 502


def test_conflict_stays_conflict(monkeypatch):
    calls = transport(monkeypatch, 409, {"detail": "private internal lock path"})
    with pytest.raises(HTTPException) as error:
        gateway.call_runtime("collection/create", {})
    assert error.value.status_code == 409
    assert "private" not in error.value.detail
    assert len(calls) == 1
