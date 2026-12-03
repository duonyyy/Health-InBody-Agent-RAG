"""api-core/tests/unit/test_memory_contract.py: tests grouped by execution owner; original assertions retained."""
from datetime import datetime, timedelta, timezone

from bodywise_agent.memory.context import select_memory_context


def test_snapshot_without_consent_cannot_supply_personal_facts():
    result = select_memory_context("Bạn nhớ gì về tôi", {"available": False,
        "confirmed_memory": [{"text": "private"}], "profile": {"medical_conditions": ["private"]}})
    assert not result.get("confirmed_memory")
    assert not result.get("profile")


def test_selection_preserves_source_and_filters_expired_unconfirmed_irrelevant_facts():
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    dietary = {"id": "diet", "kind": "dietary_preference", "text": "Tôi ăn chay",
               "status": "confirmed", "expires_at": future}
    original = {"available": True, "confirmed_memory": [dietary,
        {**dietary, "id": "expired", "expires_at": past},
        {**dietary, "id": "pending", "status": "pending"},
        {**dietary, "id": "exercise", "kind": "exercise_preference"}]}
    assert select_memory_context("Gợi ý thực đơn", original)["confirmed_memory"] == [dietary]
    assert len(original["confirmed_memory"]) == 4


def test_current_plan_question_is_not_mistaken_for_historical_memory():
    from bodywise_agent.memory.context import answer_memory_question
    assert answer_memory_question("Kế hoạch của tôi nên thay đổi ra sao?", {"available": True}) is None

def test_general_composer_uses_confirmed_local_preferences(monkeypatch):
    import time
    from bodywise_agent.agents import graph
    prompts = []
    monkeypatch.setattr(graph, "vietnamese_llm_chat_complete", lambda messages, **kw: prompts.append(messages) or "Mình đã hiểu.")
    graph.response_composer_agent({"question": "Hãy giải thích đơn giản giúp tôi.",
        "selected_agents": [graph.GENERAL_CHAT_AGENT], "history": [],
        "deadline_at": time.monotonic() + 30,
        "personalization_context": {"available": True, "confirmed_memory": [{"text": "Tôi thích câu trả lời ngắn gọn."}]},
        "safety_result": {"risk_level": "low"}, "agent_trace": [], "errors": []})
    assert "Tôi thích câu trả lời ngắn gọn." in str(prompts)
