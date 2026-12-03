"""Public-corpus privacy admission policy. Private memory never enters shared RAG.

Note: `privacy_review_status='approved'` verifies public-scope and PII removal
only; it does NOT grant or imply clinical/medical content review approval.
"""
import os
import re
from urllib.parse import urlparse

PRIVATE_KEYS = {"user_id", "patient_id", "conversation_id", "session_id", "source_message_id",
                "medical_conditions", "medical_conditions_data", "latest_measurement", "profile", "memory_facts"}


def _private_keys(value) -> bool:
    if isinstance(value, dict):
        return any(str(key).lower() in PRIVATE_KEYS
                   or (str(key).lower() == "data_scope" and item != "shared_knowledge")
                   or (str(key).lower() == "source" and str(item).lower() in
                       {"chat_history", "personal_memory", "user_profile", "zep_memory"})  # legacy provider source blocked from shared RAG
                   or _private_keys(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_private_keys(item) for item in value)
    return False


def _text_values(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _text_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from _text_values(item)
    elif isinstance(value, str):
        yield value


def validate_shared_document(record: dict, *, require_review: bool = False) -> None:
    metadata = record.get("metadata") or {}
    scope = record.get("data_scope") or metadata.get("data_scope")
    if _private_keys(record) or (scope and scope != "shared_knowledge"):
        raise ValueError("Dữ liệu cá nhân không được đưa vào kho tri thức chung.")
    if any(re.search(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:bệnh nhân|họ tên|số điện thoại)\s*:", content, re.I)
           for content in _text_values(record)):
        raise ValueError("Tài liệu có dấu hiệu định danh cá nhân; cần loại bỏ trước khi nạp.")
    if require_review:
        source = urlparse(str(record.get("source_url") or metadata.get("source_url") or ""))
        review = record.get("privacy_review_status") or metadata.get("privacy_review_status")
        if scope != "shared_knowledge" or review != "approved" or source.scheme not in {"https", "http"} or not source.netloc:
            raise ValueError("Cần nguồn công khai, phân loại shared_knowledge và privacy_review_status=approved.")


def require_staging_collection(name: str) -> str:
    """Static env-level staging allowlist check (serving names always blocked).

    For any real write operation, prefer `require_verified_staging_collection` which
    also inspects live Qdrant alias topology (fail-closed) so allowlist entries cannot
    bypass actual alias-target protection.
    """
    from bodywise_agent.rag.corpus_lifecycle import (
        get_protected_serving_aliases,
        get_staging_allowlist,
    )

    target = str(name or "").strip()
    allowed = get_staging_allowlist()
    serving = get_protected_serving_aliases()
    if not target or target not in allowed or target in serving:
        raise ValueError("Chỉ được ghi collection staging đã cấu hình; không ghi collection đang phục vụ.")
    return target


def require_verified_staging_collection(
    name: str,
    *,
    qdrant_client=None,
    corpus_version: str | None = None,
    require_corpus_version: bool = False,
    require_allowlist: bool = True,
    dry_run: bool = False,
) -> dict:
    """Full staging admission check including live Qdrant alias target verification."""
    from bodywise_agent.rag.corpus_lifecycle import verify_staging_write_target

    return verify_staging_write_target(
        name,
        qdrant_client=qdrant_client,
        corpus_version=corpus_version,
        require_corpus_version=require_corpus_version,
        require_allowlist=require_allowlist,
        dry_run=dry_run,
    )
