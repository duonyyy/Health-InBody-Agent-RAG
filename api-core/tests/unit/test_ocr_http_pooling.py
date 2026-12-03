"""api-core/tests/unit/test_http_connection_pooling.py: tests grouped by execution owner; original assertions retained."""
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from bodywise_core.api.inbody_ocr import get_ocr_session_provider, router as ocr_router
from bodywise_core.auth.context import CurrentUser, get_current_user
from bodywise_shared.runtime.http import close_http_sessions, get_shared_ocr_session

@pytest.fixture(autouse=True)
def _cleanup_sessions():
    """Ensure sessions are cleaned up before and after each test."""
    close_http_sessions()
    yield
    close_http_sessions()

def test_ocr_endpoint_uses_reusable_session(monkeypatch):
    """OCR endpoint calls the pooled session instead of creating & closing a new TCP session per request."""
    monkeypatch.setenv("FEATURE_OCR_UPLOAD", "true")
    monkeypatch.setattr("bodywise_core.api.inbody_ocr._has_health_consent", lambda _subject: True)

    pooled_session = get_shared_ocr_session()
    fake_resp = SimpleNamespace(
        status_code=200,
        json=lambda: {
            "document_type": "inbody_result",
            "parser_version": "inbody-v1",
            "status": "needs_confirmation",
            "extracted_fields": {},
            "unresolved_fields": [],
            "warnings": [],
        },
    )
    mock_post = MagicMock(return_value=fake_resp)
    monkeypatch.setattr(pooled_session, "post", mock_post)

    app = FastAPI()
    app.include_router(ocr_router)
    app.dependency_overrides[get_current_user] = lambda: CurrentUser("test-user")

    client = TestClient(app)
    response = client.post("/me/inbody-ocr", files={"file": ("report.png", b"filedata")})

    assert response.status_code == 200
    assert mock_post.called
    call_args, call_kwargs = mock_post.call_args
    assert call_args[0].endswith("/ocr/inbody")
    assert call_kwargs["files"]["file"][1] == b"filedata"

def test_ocr_endpoint_dependency_injection_override(monkeypatch):
    """OCR session provider can be overridden via FastAPI dependency injection."""
    monkeypatch.setenv("FEATURE_OCR_UPLOAD", "true")
    monkeypatch.setattr("bodywise_core.api.inbody_ocr._has_health_consent", lambda _subject: True)

    fake_session = MagicMock()
    fake_session.post.return_value = SimpleNamespace(
        status_code=200,
        json=lambda: {
            "document_type": "inbody_result",
            "parser_version": "inbody-v1",
            "status": "needs_confirmation",
            "extracted_fields": {},
            "unresolved_fields": [],
            "warnings": [],
        },
    )

    app = FastAPI()
    app.include_router(ocr_router)
    app.dependency_overrides[get_current_user] = lambda: CurrentUser("test-user")
    app.dependency_overrides[get_ocr_session_provider] = lambda: (lambda: fake_session)

    client = TestClient(app)
    response = client.post("/me/inbody-ocr", files={"file": ("report.png", b"custom-di")})

    assert response.status_code == 200
    assert fake_session.post.called
