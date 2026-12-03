"""api-core/tests/unit/test_phase04_corpus_lifecycle.py: tests grouped by execution owner; original assertions retained."""
from __future__ import annotations
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from qdrant_client.models import UpdateResult, UpdateStatus
from bodywise_agent import indexing as tasks
from bodywise_agent.pipelines import import_data
from bodywise_agent.rag import corpus_lifecycle as lc
from bodywise_agent.rag import search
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

def test_r06_all_writers_reject_serving_alias_and_physical_target_before_embed(monkeypatch, tmp_path):
    from data_pipeline.indexers.qdrant_indexer import QdrantIndexer

    fake_qdrant = _FakeAliasesQdrant(aliases={"nmk_chatbot_active": "prod_col_v1"})
    data_file = _sample_jsonl(tmp_path, [_doc("d1")])
    embed_calls = []

    monkeypatch.setattr(import_data, "get_embedding_safe", lambda texts: embed_calls.append("import") or [[0.1] * 4])
    monkeypatch.setattr(tasks, "get_embedding", lambda text: embed_calls.append("tasks") or [0.1] * 4)

    for forbidden_target in ("nmk_chatbot_active", "prod_col_v1"):
        # CLI import_data
        with pytest.raises(lc.CorpusAdmissionError):
            import_data.import_embedding_dataset(
                data_file_path=data_file,
                collection_name=forbidden_target,
                corpus_version="2026-11-18-v2",
                vector_size=4,
                qdrant_client=fake_qdrant,
                lock_dir=tmp_path / "locks",
            )
        # Celery / API task index_health_documents
        with pytest.raises(lc.CorpusAdmissionError):
            tasks.index_health_documents(
                [_doc("d1")],
                collection_name=forbidden_target,
                corpus_version="2026-11-18-v2",
                qdrant_client=fake_qdrant,
                lock_dir=str(tmp_path / "locks"),
            )
        # data_pipeline QdrantIndexer
        indexer = QdrantIndexer(vector_size=4, lock_dir=tmp_path / "locks")
        indexer._client = fake_qdrant
        fake_embedder = SimpleNamespace(embed_texts=lambda texts, dry_run=False: embed_calls.append("dp") or [[0.1] * 4])
        with pytest.raises(lc.CorpusAdmissionError):
            indexer.index_chunks(
                chunks=[{"chunk_id": "d1-1", "doc_id": "d1", "content": "Nội dung kiểm thử dài hơn 40 ký tự cho pipeline.", "content_hash": "a" * 64}],
                embedder=fake_embedder,
                collection_name=forbidden_target,
                corpus_version="2026-11-18-v2",
                dry_run=False,
            )
        # Low-level qdrant create_collection & delete_vectors
        with pytest.raises(lc.CorpusAdmissionError):
            qdrant_mod.create_collection(forbidden_target, vector_size=4, qdrant_client=fake_qdrant)
        with pytest.raises(lc.CorpusAdmissionError):
            qdrant_mod.delete_vectors(forbidden_target, ["00000000-0000-0000-0000-000000000001"], qdrant_client=fake_qdrant)

    assert embed_calls == []
    assert fake_qdrant.upsert_calls == []
    assert fake_qdrant.create_calls == []
    assert fake_qdrant.delete_calls == []

def test_r13_same_count_different_hash_detected_in_qdrant_and_bm25(tmp_path):
    from data_pipeline.indexers.bm25_indexer import export_bm25_snapshot

    chunks_a = [
        {
            "doc_id": "d1",
            "document_id": "d1",
            "chunk_id": "d1-chunk-001",
            "title": "BMI",
            "content": "BMI là chỉ số khối cơ thể giúp sàng lọc ban đầu.",
            "source": "guide",
            "content_type": "inbody_metric",
            "domain": "health_inbody",
            "content_hash": "a" * 64,
        }
    ]
    chunks_b = [
        {
            **chunks_a[0],
            "content": "BMI là chỉ số đã thay đổi nội dung nhưng cùng số lượng chunk.",
            "content_hash": "b" * 64,
        }
    ]
    fp_a = lc.compute_chunk_set_fingerprint(chunks_a)["chunk_set_fingerprint"]
    fp_b = lc.compute_chunk_set_fingerprint(chunks_b)["chunk_set_fingerprint"]
    assert fp_a != fp_b

    # Export snapshot for chunks_a, verify loading with expected fp_b fails!
    snap_path = tmp_path / "bm25.json.gz"
    export_bm25_snapshot(
        chunks=chunks_a,
        output_path=snap_path,
        collection_name=search.DEFAULT_COLLECTION_NAME,
        corpus_version="2026-11-18-v2",
        physical_collection="staging_v2",
    )
    assert search.load_search_snapshot(snap_path, expected_chunk_set_fingerprint=fp_b) is False

    # Corrupt/truncated gzip file must NEVER be marked ready!
    corrupt_path = tmp_path / "corrupt.json.gz"
    corrupt_path.write_bytes(b"\x1f\x8b\x08\x00corrupt_partial_write")
    assert search.load_search_snapshot(corrupt_path) is False
    assert search.get_search_stats()["initialized"] is False
    assert search.get_search_stats()["snapshot_error"] is not None

def test_r13_bm25_same_alias_wrong_physical_release_refused_and_explicit_degrade(monkeypatch, tmp_path):
    from data_pipeline.indexers.bm25_indexer import export_bm25_snapshot

    chunks = [
        {
            "doc_id": "d1",
            "document_id": "d1",
            "chunk_id": "d1-chunk-001",
            "title": "BMI",
            "content": "BMI là chỉ số khối cơ thể tham khảo trong đánh giá InBody.",
            "source": "guide",
            "content_type": "inbody_metric",
            "domain": "health_inbody",
        }
    ]
    snap_path = tmp_path / "bm25_v1.json.gz"
    export_bm25_snapshot(
        chunks=chunks,
        output_path=snap_path,
        collection_name=search.DEFAULT_COLLECTION_NAME,
        corpus_version="2026-11-18-v1",
        physical_collection="col_v1",
        release_id="rel-v1",
    )
    assert search.load_search_snapshot(snap_path) is True

    # Alias has moved to col_v2 while BM25 still belongs to col_v1!
    live_qdrant = _FakeAliasesQdrant(aliases={search.DEFAULT_COLLECTION_NAME: "col_v2"})

    # Default policy = refuse -> raises CorpusReleaseMismatchError (never silently mixes!)
    monkeypatch.setenv("RETRIEVAL_MISMATCH_POLICY", "refuse")
    with pytest.raises(lc.CorpusReleaseMismatchError):
        search.hybrid_search(
            "BMI là gì",
            limit=3,
            use_rerank=False,
            expand_parents=False,
            qdrant_client=live_qdrant,
        )

    # Explicit dense_only policy -> skips BM25 and labels dense_only (never "hybrid"!)
    captured_collections = []

    def fake_vector_fallback(query, **kwargs):
        captured_collections.append(kwargs.get("collection_name"))
        return [
            {
                "doc_id": "d2",
                "document_id": "d2",
                "chunk_id": "d2-1",
                "content": "BMI mới từ col_v2.",
                "similarity_score": 0.9,
                "content_type": "inbody_metric",
            }
        ]

    monkeypatch.setattr(search, "vector_search_fallback", fake_vector_fallback)
    res_dense = search.hybrid_search(
        "BMI là gì",
        limit=3,
        use_rerank=False,
        expand_parents=False,
        qdrant_client=live_qdrant,
        mismatch_policy="dense_only",
    )
    assert captured_collections == ["col_v2"]
    assert len(res_dense) == 1
    assert res_dense[0]["retrieval_mode"] == "dense_only"
    assert res_dense[0]["release_mismatch_degraded"] is True

    # A degraded fallback with zero hits must not look like a healthy empty result.
    monkeypatch.setattr(search, "vector_search_fallback", lambda *args, **kwargs: [])
    with pytest.raises(lc.CorpusReleaseMismatchError):
        search.hybrid_search("BMI là gì", use_rerank=False, expand_parents=False,
                             qdrant_client=live_qdrant, mismatch_policy="dense_only")

def test_r13_alias_switch_mid_request_does_not_mix_corpora(monkeypatch, tmp_path):
    # This case tests alias pinning with a synthetic snapshot, not a deployed release.
    monkeypatch.delenv("CORPUS_RELEASE_MANIFEST_PATH", raising=False)
    monkeypatch.setattr(search, "_search_index_metadata", {})
    from data_pipeline.indexers.bm25_indexer import export_bm25_snapshot

    chunks = [
        {
            "doc_id": "d1",
            "document_id": "d1",
            "chunk_id": "d1-chunk-001",
            "title": "BMI",
            "content": "BMI là chỉ số khối cơ thể tham khảo trong đánh giá InBody.",
            "source": "guide",
            "content_type": "inbody_metric",
            "domain": "health_inbody",
        }
    ]
    snap_path = tmp_path / "bm25_v1.json.gz"
    export_bm25_snapshot(
        chunks=chunks,
        output_path=snap_path,
        collection_name=search.DEFAULT_COLLECTION_NAME,
        corpus_version="2026-11-18-v1",
        physical_collection="col_v1",
        release_id="rel-v1",
    )
    assert search.load_search_snapshot(snap_path) is True

    # Alias points to col_v1 at request start, then switches to col_v2 right before vector search!
    live_qdrant = _FakeAliasesQdrant(aliases={search.DEFAULT_COLLECTION_NAME: "col_v1"})
    queried_collections = []

    def fake_vector_fallback(query, **kwargs):
        # Simulate external alias switch happening AFTER request pinned col_v1!
        live_qdrant.aliases[search.DEFAULT_COLLECTION_NAME] = "col_v2"
        queried_collections.append(kwargs.get("collection_name"))
        return [
            {
                "doc_id": "d1",
                "document_id": "d1",
                "chunk_id": "d1-chunk-001",
                "content": "BMI là chỉ số khối cơ thể tham khảo trong đánh giá InBody.",
                "similarity_score": 0.95,
                "content_type": "inbody_metric",
            }
        ]

    monkeypatch.setattr(search, "vector_search_fallback", fake_vector_fallback)
    results = search.hybrid_search(
        "BMI là gì",
        limit=3,
        use_rerank=False,
        expand_parents=False,
        qdrant_client=live_qdrant,
    )
    assert queried_collections == ["col_v1"]
    assert results[0]["active_physical_collection"] == "col_v1"
    assert results[0]["retrieval_mode"] == "hybrid"


def test_data_pipeline_refuses_hardcoded_version_and_offline_non_dry_run(tmp_path):
    from data_pipeline import cli as run_pipeline

    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text(
        json.dumps(
            {
                "doc_id": "d1",
                "document_id": "d1",
                "chunk_id": "d1-chunk-001",
                "title": "BMI",
                "breadcrumb": "[BMI]",
                "content": "[BMI]\nBMI là chỉ số khối cơ thể tham khảo trong đánh giá InBody.",
                "source": "guide",
                "content_type": "inbody_metric",
                "domain": "health_inbody",
                "content_hash": "a" * 64,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # BM25 stage MUST reject empty corpus_version (no silent "2026.1").
    with pytest.raises(lc.CorpusAdmissionError):
        run_pipeline.run_bm25_stage(
            corpus_version="",
            staging_collection="staging_v2",
            chunks_path=chunks_file,
            output_path=tmp_path / "bm25.json.gz",
        )

    # Qdrant stage without --dry-run MUST fail closed when Qdrant/Embedder are offline.
    offline_indexer = SimpleNamespace(is_available=lambda: False)
    offline_embedder = SimpleNamespace(is_available=lambda: False)
    with pytest.raises(RuntimeError, match="Từ chối ghi Qdrant thật"):
        run_pipeline.run_qdrant_stage(
            dry_run=False,
            corpus_version="2026-11-18-v2",
            staging_collection="staging_v2",
            chunks_path=chunks_file,
            indexer=offline_indexer,
            embedder=offline_embedder,
        )
