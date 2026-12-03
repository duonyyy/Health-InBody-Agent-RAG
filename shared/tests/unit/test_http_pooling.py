"""api-core/tests/unit/test_http_connection_pooling.py: tests grouped by execution owner; original assertions retained."""
import pytest
from requests.adapters import HTTPAdapter
from bodywise_shared.runtime.http import (
    close_http_sessions,
    create_pooled_session,
    get_shared_llm_session,
    get_shared_ocr_session,
)

@pytest.fixture(autouse=True)
def _cleanup_sessions():
    """Ensure sessions are cleaned up before and after each test."""
    close_http_sessions()
    yield
    close_http_sessions()

def test_create_pooled_session_configuration():
    session = create_pooled_session(
        pool_connections=15,
        pool_maxsize=30,
        max_retries=0,
        trust_env=False,
    )
    try:
        assert session.trust_env is False
        http_adapter = session.adapters.get("http://")
        https_adapter = session.adapters.get("https://")
        assert isinstance(http_adapter, HTTPAdapter)
        assert isinstance(https_adapter, HTTPAdapter)
        assert http_adapter._pool_connections == 15
        assert http_adapter._pool_maxsize == 30
    finally:
        session.close()

def test_llm_session_singleton_and_pooling():
    session1 = get_shared_llm_session()
    session2 = get_shared_llm_session()
    # Must be the exact same session instance (connection reuse)
    assert session1 is session2
    assert session1.trust_env is False

    adapter = session1.adapters.get("http://")
    assert isinstance(adapter, HTTPAdapter)
    assert adapter._pool_connections >= 10
    assert adapter._pool_maxsize >= 20

def test_ocr_session_singleton_and_pooling():
    session1 = get_shared_ocr_session()
    session2 = get_shared_ocr_session()
    # Must be the exact same session instance (connection reuse)
    assert session1 is session2
    assert session1.trust_env is False

    adapter = session1.adapters.get("http://")
    assert isinstance(adapter, HTTPAdapter)
    assert adapter._pool_connections >= 5
    assert adapter._pool_maxsize >= 10

def test_close_http_sessions_resets_singletons():
    session_llm = get_shared_llm_session()
    session_ocr = get_shared_ocr_session()

    close_http_sessions()

    # Next call must create new sessions
    session_llm_new = get_shared_llm_session()
    session_ocr_new = get_shared_ocr_session()

    assert session_llm_new is not session_llm
    assert session_ocr_new is not session_ocr
