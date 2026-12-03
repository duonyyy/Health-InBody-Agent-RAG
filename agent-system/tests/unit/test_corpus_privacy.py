"""api-core/tests/unit/test_corpus_privacy.py: tests grouped by execution owner; original assertions retained."""
import pytest
from bodywise_agent.rag.corpus_policy import validate_shared_document, require_staging_collection

def test_private_metadata_and_pii_are_rejected_even_if_declared_public():
    approved = {"data_scope": "shared_knowledge", "privacy_review_status": "approved", "source_url": "https://example.org/article"}
    validate_shared_document({"content": "Tài liệu kiến thức chung về cơ thể.", "metadata": approved}, require_review=True)
    for document in (
        {"content": "Tài liệu", "metadata": {**approved, "user_id": "alice"}},
        {"content": "Liên hệ alice@example.com", "metadata": approved},
        {"content": "Bệnh nhân: Nguyễn A, cân nặng 72 kg", "metadata": approved},
        {"content": "Tài liệu", "metadata": {"data_scope": "personal"}},
        {**approved, "metadata": {"data_scope": "personal"}, "content": "Tài liệu"},
        {**approved, "title": "Bệnh nhân: Nguyễn A", "content": "Tài liệu"},
        {**approved, "page_content": "alice@example.com"},
        {**approved, "source": "chat_history", "content": "Tài liệu"},
    ):
        with pytest.raises(ValueError):
            validate_shared_document(document, require_review=True)

def test_serving_collection_cannot_be_written_by_admin_api(monkeypatch):
    monkeypatch.setenv("CORPUS_STAGING_COLLECTIONS", "staging-v1,nmk_chatbot_active")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", "nmk_chatbot_active")
    assert require_staging_collection("staging-v1") == "staging-v1"
    for name in ("nmk_chatbot_active", "unapproved"):
        with pytest.raises(ValueError):
            require_staging_collection(name)
