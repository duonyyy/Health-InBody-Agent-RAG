"""api-core/tests/unit/test_greeting_safety_regression.py: tests grouped by execution owner; original assertions retained."""
import pytest
from fastapi.testclient import TestClient
from bodywise_agent.agents import graph
from bodywise_agent.agents.nodes import supervisor as router
from bodywise_agent.agents.nodes import normalize
from bodywise_core.api import app as api
from bodywise_core.memory import chat

def forbidden(*args, **kwargs):
    pytest.fail("Unexpected provider, storage, queue, or tool call")

@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "development")
    for name in ("openai_chat_complete", "vietnamese_llm_chat_complete",
                 "rewrite_query_to_multi_queries", "tavily_search_health"):
        monkeypatch.setattr(graph, name, forbidden)
    monkeypatch.setattr(graph, "RAG_MAX_RETRIEVAL_QUERIES", 1)
    monkeypatch.setattr(router, "detect_route", forbidden)
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context",
                        lambda subject: {"available": False})

@pytest.mark.parametrize("endpoint", ["/agent/answer", "/chat/complete"])
@pytest.mark.parametrize("question, expected", [
    ("Xin chào, tính BMI 72kg 170cm", "inbody_tools"),
    ("Xin chào, tôi bị tiểu đường, hỏi liều thuốc", None),
])
def test_http_contract_for_mixed_greeting(isolated, monkeypatch, endpoint, question, expected, agent_http):
    monkeypatch.setattr(graph, "hybrid_search", lambda *args, **kwargs: [])
    body = {"question": question} if endpoint == "/agent/answer" else {"user_message": question, "sync_request": True}
    response = TestClient(api.app).post(endpoint, headers={"X-Dev-User-Id": "synthetic-fix02"}, json=body)
    assert response.status_code == 200
    result = response.json() if endpoint == "/agent/answer" else response.json()["response"]
    assert result["fast_path"] == expected
    if expected is None:
        answer = result["answer"] if endpoint == "/agent/answer" else result["content"]
        assert result["safety_result"]["recommended_action"] in answer
    else:
        assert result["tool_results"][0]["result"]["bmi"] == 24.91

@pytest.mark.parametrize("endpoint, sync", [("/agent/answer", True), ("/chat/complete", True), ("/chat/complete", False)])
def test_greeting_urgent_invalid_bypasses_storage_and_queue(isolated, monkeypatch, endpoint, sync):
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context", forbidden)
    monkeypatch.setattr(graph, "hybrid_search", forbidden)
    monkeypatch.setattr(normalize, "detect_user_intent", forbidden)
    for name in ("create_task", "load_history", "open_conversation", "record_turn"):
        monkeypatch.setattr(chat.store, name, forbidden)
    monkeypatch.setattr(api.llm_handle_message, "apply_async", forbidden, raising=False)
    question = "Xin chào, tôi đau ngực và khó thở, BMI -72kg 170cm"
    body = {"question": question} if endpoint == "/agent/answer" else {"user_message": question, "sync_request": sync}
    response = TestClient(api.app).post(endpoint, headers={"X-Dev-User-Id": "synthetic-fix02"}, json=body)
    assert response.status_code == 200
    result = response.json() if endpoint == "/agent/answer" else response.json()["response"]
    assert result["fast_path"] == "urgent_safety"
    answer = result["answer"] if endpoint == "/agent/answer" else result["content"]
    assert "dừng tập ngay" in answer

def test_greeting_urgent_with_saved_condition_still_bypasses_graph(isolated, monkeypatch):
    monkeypatch.setattr(graph, "hybrid_search", forbidden)
    monkeypatch.setattr(normalize, "detect_user_intent", forbidden)
    result = graph.multi_agent_handle("Xin chào, tôi đau ngực và khó thở", user_profile={
        "available": True, "profile": {"medical_conditions": ["tăng huyết áp"]}})
    assert result["fast_path"] == "urgent_safety"
    assert result["safety_result"]["risk_level"] == "urgent"
    assert result["selected_agents"] == []
    assert "dừng tập ngay" in result["content"]
