"""Harness telemetry must not expose generated personal health content."""
import logging
import time

from bodywise_agent.agents import graph


def test_composer_does_not_log_answer_or_verified_excerpt(monkeypatch, caplog):
    private_text = "Hồ sơ riêng synthetic-private-42 cân nặng 73.25 kg."
    monkeypatch.setattr(graph, "vietnamese_llm_chat_complete", lambda *a, **kw: private_text)
    with caplog.at_level(logging.INFO):
        result = graph.response_composer_agent({
            "question": "Hãy trả lời đơn giản.", "selected_agents": [graph.GENERAL_CHAT_AGENT],
            "history": [], "deadline_monotonic": time.monotonic() + 30,
            "personalization_context": {"available": True}, "safety_result": {"risk_level": "low"},
            "agent_trace": [], "errors": [],
        })
    assert private_text in result["final_answer"]
    assert "synthetic-private-42" not in caplog.text
    assert "73.25" not in caplog.text
