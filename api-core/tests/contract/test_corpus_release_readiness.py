"""Corpus release readiness across pipeline, Agent and Core HTTP."""
from bodywise_agent.rag import search

def test_r13_readiness_and_search_refuse_corrupt_or_mismatched_bm25_snapshot(monkeypatch, tmp_path, agent_http):
    import importlib
    import os
    os.environ.setdefault("DATABASE_URL", "sqlite://")
    from fastapi.testclient import TestClient

    api = importlib.import_module("bodywise_core.api.app")
    monkeypatch.setenv("AUTH_MODE", "development")

    # 1. Corrupt snapshot makes /health/ready return 503 with corpus_release_sync=False!
    corrupt = tmp_path / "corrupt_bm25.json.gz"
    corrupt.write_bytes(b"not-a-valid-gzip")
    assert search.load_search_snapshot(corrupt) is False

    response = TestClient(agent_http.app).get("/internal/v1/ready", headers={"X-Agent-Service-Key": os.environ["AGENT_SERVICE_KEY"]})
    assert response.status_code == 503

    # 2. Mismatched release causes /search to return 503 (never silently mix corpora).
    from data_pipeline.indexers.bm25_indexer import export_bm25_snapshot

    snap_path = tmp_path / "bm25_v1.json.gz"
    export_bm25_snapshot(
        chunks=[
            {
                "doc_id": "d1",
                "document_id": "d1",
                "chunk_id": "d1-1",
                "title": "BMI",
                "content": "BMI là chỉ số khối cơ thể tham khảo trong đánh giá InBody.",
                "source": "guide",
                "content_type": "inbody_metric",
                "domain": "health_inbody",
            }
        ],
        output_path=snap_path,
        collection_name=search.DEFAULT_COLLECTION_NAME,
        corpus_version="2026-11-18-v1",
        physical_collection="col_v1",
        release_id="rel-v1",
    )
    assert search.load_search_snapshot(snap_path) is True
    monkeypatch.setenv("RETRIEVAL_MISMATCH_POLICY", "refuse")
    monkeypatch.setattr(search, "_resolve_alias_target", lambda alias, qdrant_client=None: "col_v2")

    client = TestClient(api.app)
    resp = client.post("/search", json={"query": "BMI là gì", "limit": 3, "use_rerank": False})
    assert resp.status_code == 503
