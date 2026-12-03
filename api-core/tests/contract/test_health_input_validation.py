"""api-core/tests/unit/test_health_input_validation.py: tests grouped by execution owner; original assertions retained."""
import pytest
from fastapi.testclient import TestClient
from bodywise_agent.agents import graph
from bodywise_core.api import app as api
from bodywise_core.memory import chat

def forbidden(*args, **kwargs):
    pytest.fail("Invalid input or urgent safety must not reach storage/provider/queue")

@pytest.mark.parametrize("sync", [True, False])
def test_urgent_invalid_input_still_bypasses_storage_and_queue(monkeypatch, sync):
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context", forbidden)
    monkeypatch.setattr(api.memory_store, "create_task", forbidden)
    monkeypatch.setattr(graph, "hybrid_search", forbidden)
    monkeypatch.setattr(graph, "openai_chat_complete", forbidden)
    response = TestClient(api.app).post("/chat/complete", headers={"X-Dev-User-Id": "synthetic-fix01"},
        json={"user_message": "Tôi đau ngực và khó thở, BMI -72kg, 170cm", "sync_request": sync})
    assert response.status_code == 200
    assert response.json()["response"]["fast_path"] == "urgent_safety"
