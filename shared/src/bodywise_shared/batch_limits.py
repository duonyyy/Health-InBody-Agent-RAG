"""Pure corpus batch limits shared by Core and Agent HTTP boundaries."""
import os
from typing import Mapping, Sequence, Any

DEFAULT_INDEX_MAX_BATCH_DOCS = 50
DEFAULT_INDEX_MAX_BATCH_CHARS = 250000


class IndexBatchLimitError(ValueError):
    """Batch exceeds the configured document or character budget."""


def _limit(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        return max(minimum, min(maximum, int(os.getenv(name, str(default)))))
    except ValueError:
        return default


def validate_index_batch_limits(documents: Sequence[Mapping[str, Any]]) -> None:
    max_docs = _limit("INDEX_MAX_BATCH_DOCS", DEFAULT_INDEX_MAX_BATCH_DOCS, 1, 100)
    if len(documents) > max_docs:
        raise IndexBatchLimitError(f"Số tài liệu trong một lô vượt quá giới hạn ({max_docs}).")
    max_chars = _limit("INDEX_MAX_BATCH_CHARS", DEFAULT_INDEX_MAX_BATCH_CHARS, 1000, 2000000)
    total_chars = sum(
        len(str(doc.get("content") or doc.get("page_content") or ""))
        + len(str(doc.get("question") or doc.get("title") or ""))
        for doc in documents if isinstance(doc, dict)
    )
    if total_chars > max_chars:
        raise IndexBatchLimitError(f"Tổng dung lượng văn bản trong lô vượt quá giới hạn ({max_chars} ký tự).")
