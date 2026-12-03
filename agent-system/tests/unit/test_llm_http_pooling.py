"""api-core/tests/unit/test_http_connection_pooling.py: tests grouped by execution owner; original assertions retained."""
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from bodywise_shared.runtime.http import close_http_sessions, get_shared_llm_session
from bodywise_agent.llm import client as llm_client

@pytest.fixture(autouse=True)
def _cleanup_sessions():
    """Ensure sessions are cleaned up before and after each test."""
    close_http_sessions()
    yield
    close_http_sessions()

def test_llm_client_uses_pooled_session(monkeypatch):
    """When requests.post is not monkeypatched, llm_client routes calls through pooled session."""
    pooled_session = get_shared_llm_session()
    fake_resp = SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {"message": {"content": "pooled response"}},
    )

    mock_post = MagicMock(return_value=fake_resp)
    monkeypatch.setattr(pooled_session, "post", mock_post)

    result = llm_client._chat_with_ollama(
        [{"role": "user", "content": "hello"}],
        model="pooled-model",
        think=False,
        timeout=5.0,
    )

    assert result == "pooled response"
    assert mock_post.called
    call_args, call_kwargs = mock_post.call_args
    assert "api/chat" in call_args[0]
    assert call_kwargs["json"]["model"] == "pooled-model"
