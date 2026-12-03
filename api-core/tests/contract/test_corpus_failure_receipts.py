"""api-core/tests/unit/test_phase04_corpus_lifecycle.py: tests grouped by execution owner; original assertions retained."""
from __future__ import annotations
import json
from pathlib import Path
from types import SimpleNamespace
from qdrant_client.models import UpdateResult, UpdateStatus
from bodywise_agent import indexing as tasks
from bodywise_agent.pipelines import import_data
from bodywise_agent.rag.qdrant import client as qdrant_mod

class _FakeAliasesQdrant:
    """Fake Qdrant client with configurable aliases, points, and batch failure injection."""

    def __init__(
        self,
        *,
        aliases: dict[str, str] | None = None,
        fail_aliases: bool = False,
        upsert_outcomes: list | None = None,
        points_by_collection: dict[str, list] | None = None,
        vector_size: int = 4,
    ):
        self.aliases = dict(aliases or {"nmk_chatbot_active": "prod_col_v1"})
        self.fail_aliases = fail_aliases
        self.upsert_outcomes = list(upsert_outcomes or [])
        self.points_by_collection = {
            k: list(v) for k, v in (points_by_collection or {}).items()
        }
        self.vector_size = vector_size
        self.upsert_calls: list[dict] = []
        self.create_calls: list[str] = []
        self.delete_calls: list[str] = []
        self.alias_updates: list = []

    def get_aliases(self):
        if self.fail_aliases:
            raise ConnectionError("Qdrant unreachable")
        items = [
            SimpleNamespace(alias_name=alias, collection_name=target)
            for alias, target in self.aliases.items()
        ]
        return SimpleNamespace(aliases=items)

    def get_collections(self):
        names = set(self.points_by_collection.keys()) | set(self.aliases.values())
        return SimpleNamespace(collections=[SimpleNamespace(name=n) for n in sorted(names)])

    def get_collection(self, collection_name: str):
        pts = self.points_by_collection.get(collection_name, [])
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(vectors=SimpleNamespace(size=self.vector_size))
            ),
            points_count=len(pts),
            vectors_count=len(pts),
            indexed_vectors_count=len(pts),
            status="green",
            optimizer_status="ok",
            payload_schema={"content_type": {}, "document_id": {}, "corpus_version": {}, "content_hash": {}},
        )

    def create_collection(self, collection_name: str, **kwargs):
        self.create_calls.append(collection_name)
        self.points_by_collection.setdefault(collection_name, [])
        return True

    def create_payload_index(self, **kwargs):
        return UpdateResult(operation_id=1, status=UpdateStatus.COMPLETED)

    def upsert(self, collection_name: str, points, wait: bool = True):
        self.upsert_calls.append(
            {"collection_name": collection_name, "count": len(points), "wait": wait}
        )
        if self.upsert_outcomes:
            outcome = self.upsert_outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            if isinstance(outcome, UpdateResult) and outcome.status == UpdateStatus.COMPLETED:
                self.points_by_collection.setdefault(collection_name, []).extend(points)
            return outcome
        self.points_by_collection.setdefault(collection_name, []).extend(points)
        return UpdateResult(operation_id=len(self.upsert_calls), status=UpdateStatus.COMPLETED)

    def scroll(self, collection_name: str, limit: int = 100, offset=None, **kwargs):
        pts = self.points_by_collection.get(collection_name, [])
        return pts, None

    def delete(self, collection_name: str, points_selector, wait: bool = True):
        self.delete_calls.append(collection_name)
        return UpdateResult(operation_id=1, status=UpdateStatus.COMPLETED)

    def update_collection_aliases(self, change_aliases_operations):
        self.alias_updates.append(change_aliases_operations)
        return True

def _sample_jsonl(tmp_path: Path, docs: list[dict]) -> Path:
    path = tmp_path / "corpus.jsonl"
    path.write_text(
        "\n".join(json.dumps(d, ensure_ascii=False) for d in docs) + "\n",
        encoding="utf-8",
    )
    return path

def _doc(doc_id: str, content: str | None = None, content_type: str = "inbody_metric") -> dict:
    return {
        "doc_id": doc_id,
        "document_id": doc_id,
        "title": f"Tài liệu {doc_id}",
        "content": content
        or f"Nội dung chuẩn hóa về chỉ số InBody và sức khỏe cho tài liệu {doc_id} đủ độ dài tối thiểu.",
        "source": "synthetic_test",
        "content_type": content_type,
        "domain": "health_inbody",
        "language": "vi",
        "metadata": {"source_url": "https://example.test/health"},
    }

def test_r12_api_indexing_returns_http_502_on_writer_failure_and_never_200_true(monkeypatch, tmp_path, agent_http):
    import importlib
    import os
    os.environ.setdefault("DATABASE_URL", "sqlite://")
    from fastapi.testclient import TestClient
    from bodywise_core.auth.context import CurrentUser, get_current_user

    api = importlib.import_module("bodywise_core.api.app")
    fake_qdrant = _FakeAliasesQdrant(
        aliases={"nmk_chatbot_active": "prod_col_v1"},
        upsert_outcomes=[
            RuntimeError("Qdrant write exploded on /documents/index"),
            RuntimeError("Qdrant write exploded on /data/import"),
        ],
    )
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("ENABLE_CORPUS_ADMIN_API", "true")
    monkeypatch.setenv("CORPUS_STAGING_COLLECTIONS", "staging_v2")
    monkeypatch.setenv("CORPUS_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setattr(qdrant_mod, "client", fake_qdrant)
    monkeypatch.setattr(tasks, "get_embedding", lambda text: [0.1, 0.2, 0.3, 0.4])

    doc = {
        "doc_id": "d-fail-1",
        "title": "Test",
        "content": "Nội dung kiến thức chung về BMI đủ dài để tách chunk và kiểm tra lỗi ghi.",
        "data_scope": "shared_knowledge",
        "privacy_review_status": "approved",
        "source_url": "https://example.org/bmi",
    }
    client = TestClient(api.app)
    api.app.dependency_overrides[get_current_user] = lambda: CurrentUser("admin", scopes=("corpus:write",))
    try:
        resp_index = client.post(
            "/documents/index",
            json={"collection_name": "staging_v2", "documents": [doc]},
        )
        assert resp_index.status_code == 502
        assert len(fake_qdrant.upsert_calls) == 1
        body = resp_index.json()
        assert body["status"] is False
        assert body["result"]["ok"] is False
        assert body["result"]["indexed"] == 0
        assert body["result"]["failed_documents"] == 1

        resp_import = client.post(
            "/data/import",
            json={"collection_name": "staging_v2", "documents": [doc]},
        )
        assert resp_import.status_code == 502
        assert resp_import.json()["success"] is False

        # Verify CLI import_data exits non-zero when writer fails.
        data_file = _sample_jsonl(tmp_path, [_doc("d1")])
        monkeypatch.setattr(import_data, "get_embedding_safe", lambda texts: [[0.1, 0.2, 0.3, 0.4] for _ in texts])
        exit_code = import_data.main(
            [
                "--data-file", str(data_file),
                "--collection", "nmk_chatbot_active",
                "--corpus-version", "2026-11-18-v2",
                "--vector-size", "4",
                "--lock-dir", str(tmp_path / "locks"),
            ]
        )
        assert exit_code != 0
    finally:
        api.app.dependency_overrides.pop(get_current_user, None)
