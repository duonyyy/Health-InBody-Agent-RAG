"""api-core/tests/unit/test_phase3_retrieval_regression.py: tests grouped by execution owner; original assertions retained."""


def test_core_urgent_has_no_provider_or_retrieval_dependency(monkeypatch):
    from bodywise_core.memory import chat
    def forbidden(*args, **kwargs):
        raise AssertionError("urgent reached dependency")
    monkeypatch.setattr(chat, "execute_remote_agent", forbidden)
    monkeypatch.setattr(chat.profiles, "safe_build_confirmed_context", forbidden)
    result = chat.run_chat("Tôi đau ngực và khó thở", "synthetic-user")
    assert result["fast_path"] == "urgent_safety"
    assert "dừng tập" in result["content"].lower()
