"""api-core/tests/unit/test_health_input_validation.py: tests grouped by execution owner; original assertions retained."""
import pytest
from fastapi.testclient import TestClient
from bodywise_core.api import app as api
from bodywise_core.memory import chat

def forbidden(*args, **kwargs):
    pytest.fail("Invalid input or urgent safety must not reach storage/provider/queue")

INVALID = ["-72kg, 170cm", "−72kg, 170cm", "0kg, 170cm", "501kg, 170cm",
           "72kg, -1m70", "72kg, -170cm", "72kg, 301cm", "72kg, 2cm",
           "PBF -1%", "PBF 101%", "mỡ nội tạng -1", "mỡ nội tạng 101"]

@pytest.mark.parametrize("endpoint, sync", [("/agent/answer", True), ("/chat/complete", True),
                                           ("/chat/complete", False)])
@pytest.mark.parametrize("metrics", INVALID)
def test_invalid_chat_returns_422_before_storage_or_dispatch(monkeypatch, endpoint, sync, metrics):
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context", forbidden)
    monkeypatch.setattr(api.memory_store, "create_task", forbidden)
    monkeypatch.setattr(api.memory_store, "load_history", forbidden)
    monkeypatch.setattr(api.llm_handle_message, "apply_async", forbidden, raising=False)
    payload = {"question": "Tính giúp tôi: " + metrics} if endpoint == "/agent/answer" else {
        "user_message": "Tính giúp tôi: " + metrics, "sync_request": sync}
    response = TestClient(api.app).post(endpoint, headers={"X-Dev-User-Id": "synthetic-fix01"}, json=payload)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert metrics not in response.json()["detail"]

def test_worker_path_rejects_invalid_input_before_database(monkeypatch):
    from bodywise_shared.safety.validation import InvalidHealthInput
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context", forbidden)
    with pytest.raises(InvalidHealthInput):
        chat.run_chat("BMI -72kg, 170cm", "synthetic-fix01")
