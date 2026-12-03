"""api-core/tests/unit/test_shared_batch_limits.py: tests grouped by execution owner; original assertions retained."""
import pytest

def test_default_count_boundary(monkeypatch):
    from bodywise_shared.batch_limits import validate_index_batch_limits, IndexBatchLimitError
    monkeypatch.delenv("INDEX_MAX_BATCH_DOCS", raising=False)
    validate_index_batch_limits([{}] * 50)
    with pytest.raises(IndexBatchLimitError):
        validate_index_batch_limits([{}] * 51)

@pytest.mark.parametrize("raw", ["", "invalid", "50"])
def test_invalid_or_default_environment_is_consistent(monkeypatch, raw):
    from bodywise_shared.batch_limits import validate_index_batch_limits, IndexBatchLimitError
    monkeypatch.setenv("INDEX_MAX_BATCH_DOCS", raw)
    with pytest.raises(IndexBatchLimitError):
        validate_index_batch_limits([{}] * 51)

def test_character_budget_includes_title_and_fallback_content(monkeypatch):
    from bodywise_shared.batch_limits import validate_index_batch_limits, IndexBatchLimitError
    monkeypatch.setenv("INDEX_MAX_BATCH_CHARS", "1000")
    validate_index_batch_limits([{"page_content": "á" * 990, "title": "a" * 10}])
    with pytest.raises(IndexBatchLimitError):
        validate_index_batch_limits([{"page_content": "á" * 991, "title": "a" * 10}])
