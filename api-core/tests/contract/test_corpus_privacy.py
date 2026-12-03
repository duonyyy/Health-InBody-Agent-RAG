"""api-core/tests/unit/test_corpus_privacy.py: tests grouped by execution owner; original assertions retained."""


def test_http_corpus_requires_trusted_admin_and_rejects_batch_before_write(monkeypatch, agent_http):
    import os
    import importlib
    os.environ.setdefault("DATABASE_URL", "sqlite://")
    from fastapi.testclient import TestClient
    from bodywise_core.auth.context import get_current_user, CurrentUser
    from bodywise_agent.rag.qdrant import client as qdrant_mod
    api = importlib.import_module("bodywise_core.api.app")
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("ENABLE_CORPUS_ADMIN_API", "true")
    monkeypatch.setenv("CORPUS_STAGING_COLLECTIONS", "staging-v1")

    class _Alias:
        def __init__(self, alias_name, collection_name):
            self.alias_name = alias_name
            self.collection_name = collection_name

    class _FakeQdrant:
        def get_aliases(self):
            return type("Resp", (), {"aliases": [_Alias("nmk_chatbot_active", "prod-v0")]})()

    monkeypatch.setattr(qdrant_mod, "client", _FakeQdrant())
    writes = []
    from bodywise_agent import corpus as agent_corpus
    monkeypatch.setattr(agent_corpus, "index_health_documents", lambda *a, **k: writes.append(a) or {"ok": True, "indexed": 1})
    document = {"content": "Kiến thức chung.", "data_scope": "shared_knowledge",
                "privacy_review_status": "approved", "source_url": "https://example.org/article"}
    payload = {"collection_name": "staging-v1", "documents": [document]}
    client = TestClient(api.app)
    assert client.post("/documents/index", json=payload).status_code == 401
    assert client.post("/documents/index", headers={"X-Dev-User-Id": "admin"}, json=payload).status_code == 403
    api.app.dependency_overrides[get_current_user] = lambda: CurrentUser("admin", scopes=("corpus:write",))
    try:
        private = {**document, "metadata": {"user_id": "alice"}}
        assert client.post("/documents/index", json={**payload, "documents": [document, private]}).status_code == 422
        assert writes == []
        assert client.post("/documents/index", json=payload).status_code == 200
        assert len(writes) == 1
    finally:
        api.app.dependency_overrides.pop(get_current_user, None)
