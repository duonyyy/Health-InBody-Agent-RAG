"""api-core/tests/unit/test_phase03_deadline_and_load.py: tests grouped by execution owner; original assertions retained."""
import asyncio
import threading
import time
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from bodywise_agent.agents import graph
from bodywise_core.api import app as api_app
from bodywise_shared.runtime import cache as cache_mod
from bodywise_shared.runtime import execution as exec_mod
from bodywise_core.runtime import rate_limit as rl_mod
from bodywise_shared.runtime.budget import RequestBudget
from bodywise_core.memory import store as memory_store
from bodywise_core.memory import chat as chat_mod
from bodywise_core.persistence import personalization_service as profiles

@pytest.fixture(autouse=True)
def _reset_phase3_runtime(monkeypatch):
    """Ensure clean lanes, rate limits, and non-blocking cache for every test."""
    exec_mod.reset_lanes(wait=False)
    rl_mod.reset_local_rate_limits()
    monkeypatch.setattr(cache_mod, "get_redis_client", lambda *a, **k: None)
    monkeypatch.setattr(rl_mod, "get_redis_client", lambda *a, **k: None)
    yield
    exec_mod.reset_lanes(wait=False)
    rl_mod.reset_local_rate_limits()

def test_urgent_fast_path_succeeds_under_saturated_lanes_with_zero_dependencies(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "development")

    def forbidden(name):
        def _fail(*args, **kwargs):
            raise AssertionError(f"{name} must NEVER be called on urgent fast path")
        return _fail

    monkeypatch.setattr(profiles, "safe_build_confirmed_context", forbidden("db_context"))
    monkeypatch.setattr(memory_store, "load_history", forbidden("load_history"))
    monkeypatch.setattr(memory_store, "create_task", forbidden("create_task"))
    monkeypatch.setattr(graph, "openai_chat_complete", forbidden("openai_chat_complete"))
    monkeypatch.setattr(graph, "vietnamese_llm_chat_complete", forbidden("vietnamese_llm"))
    monkeypatch.setattr(graph, "hybrid_search", forbidden("hybrid_search"))
    monkeypatch.setattr(graph, "rerank_documents", forbidden("rerank_documents"))
    monkeypatch.setattr(graph, "tavily_search_health", forbidden("tavily_search_health"))

    # Saturate search and chat lanes completely
    exec_mod.configure_lane("search", max_concurrency=1, max_queue=0, queue_timeout_seconds=0.5)
    exec_mod.configure_lane("chat", max_concurrency=1, max_queue=0, queue_timeout_seconds=0.5)

    hold = threading.Event()
    search_started = threading.Event()
    chat_started = threading.Event()

    def slow_search(*args, **kwargs):
        search_started.set()
        hold.wait(timeout=2.0)
        return []

    monkeypatch.setattr(api_app, "hybrid_search", slow_search)

    async def run_under_saturation():
        fake_req = SimpleNamespace(headers={}, state=SimpleNamespace(), client=SimpleNamespace(host="127.0.0.1"))
        # Occupy chat lane directly
        chat_blocker = asyncio.create_task(
            exec_mod.get_lane("chat").run(
                lambda: (chat_started.set(), hold.wait(timeout=2.0)),
                budget=RequestBudget.start(5.0),
            )
        )
        # Occupy search lane via endpoint
        search_blocker = asyncio.create_task(
            api_app.search_endpoint(api_app.SearchRequest(query="bmi", limit=3, use_rerank=False), fake_req)
        )
        for _ in range(50):
            if search_started.is_set() and chat_started.is_set():
                break
            await asyncio.sleep(0.01)

        assert exec_mod.get_lane("search").stats()["active"] == 1
        assert exec_mod.get_lane("chat").stats()["active"] == 1

        # Now forbid rate_limit & Valkey too — urgent MUST NOT touch them!
        monkeypatch.setattr(api_app, "enforce_rate_limit", forbidden("rate_limit"))

        # Fire urgent on both /agent/answer and /chat/complete while lanes are 100% saturated
        from bodywise_core.auth.context import CurrentUser
        user = CurrentUser(subject="alice", auth_source="development_header")

        t0 = time.perf_counter()
        ans = await api_app.agent_answer(
            api_app.AgentRequest(question="Tôi đau ngực và khó thở khi tập."),
            current_user=user,
        )
        comp = await api_app.complete(
            api_app.CompleteRequest(user_message="Tôi bị đau ngực và khó thở.", sync_request=False),
            current_user=user,
        )
        urgent_ms = (time.perf_counter() - t0) * 1000.0

        assert ans["fast_path"] == "urgent_safety"
        assert ans["safety_result"]["risk_level"] == "urgent"
        assert comp["response"]["fast_path"] == "urgent_safety"
        assert urgent_ms < 100.0

        hold.set()
        await asyncio.gather(chat_blocker, search_blocker, return_exceptions=True)

    try:
        asyncio.run(run_under_saturation())
    finally:
        hold.set()

def test_greeting_and_bmi_low_risk_fast_paths_preserve_contract(monkeypatch, agent_http):
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setattr(
        profiles,
        "safe_build_confirmed_context",
        lambda subject: {"available": False, "reason": "no_profile", "provenance": []},
    )
    monkeypatch.setattr(
        graph,
        "openai_chat_complete",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("LLM must not run on low-risk fast path")),
    )
    monkeypatch.setattr(
        graph,
        "hybrid_search",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("RAG must not run on low-risk fast path")),
    )
    client = TestClient(api_app.app)
    headers = {"X-Dev-User-Id": "phase3-fast-user"}

    greeting = client.post("/agent/answer", headers=headers, json={"question": "Xin chào"})
    assert greeting.status_code == 200
    assert greeting.json()["fast_path"] == "general_chat"

    bmi = client.post(
        "/agent/answer",
        headers=headers,
        json={"question": "Tôi nặng 72kg, cao 170cm. Tính BMI giúp tôi."},
    )
    assert bmi.status_code == 200
    assert bmi.json()["fast_path"] == "inbody_tools"
    assert bmi.json()["tool_results"][0]["result"]["bmi"] == 24.91


def test_medical_caution_preserves_recommended_action_when_budget_exhausted(monkeypatch):
    action = "Nên hỏi bác sĩ điều trị trước khi thay đổi thuốc hoặc kế hoạch tập luyện."
    state = {
        "question": "Tôi bị tiểu đường type 2, nên ăn thế nào?",
        "selected_agents": [graph.RAG_AGENT],
        "selected_capabilities": [graph.RAG_AGENT],
        "deadline_monotonic": time.monotonic() - 1.0,
        "retrieved_docs": [],
        "evidence": [],
        "tool_results": [],
        "safety_result": {
            "risk_level": "medical_caution",
            "disclaimer": "Thông tin chỉ mang tính tham khảo.",
            "recommended_action": action,
        },
        "agent_trace": [],
        "errors": [],
        "limitations": [],
    }
    monkeypatch.setattr(
        graph,
        "openai_chat_complete",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("LLM must not run when deadline exhausted")),
    )
    out = graph.response_composer_agent(state)
    assert action in out["final_answer"]
    assert any("deadline" in err.lower() for err in out["errors"])

    # Also verify run_chat timeout before graph preserves medical_caution recommended_action.
    monkeypatch.setattr(
        profiles,
        "safe_build_confirmed_context",
        lambda subject: {
            "available": True,
            "profile": {"medical_conditions": ["tiểu đường"]},
            "provenance": [],
        },
    )
    monkeypatch.setattr(memory_store, "open_conversation", lambda *a, **k: {"conversation_id": "c-1"})
    monkeypatch.setattr(
        chat_mod,
        "execute_remote_agent",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("graph must not run when budget expired")),
    )
    chat_res = chat_mod.run_chat(
        "Tôi bị tiểu đường, nên điều chỉnh liều thuốc không?",
        "alice",
        deadline_monotonic=time.monotonic() - 1.0,
    )
    assert chat_res["status"] == "degraded"
    assert chat_res["safety_result"]["risk_level"] == "medical_caution"
    assert chat_res["safety_result"]["recommended_action"] in chat_res["content"]
