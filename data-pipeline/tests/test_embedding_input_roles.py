"""api-core/tests/unit/test_embedding_input_roles.py: tests grouped by execution owner; original assertions retained."""


def test_pipeline_embedding_uses_passage_prefix(monkeypatch):
    from data_pipeline.embedder import client

    monkeypatch.setenv("EMBEDDING_PASSAGE_PREFIX", "passage: ")
    sent = []
    class Response:
        status_code = 200
        def json(self):
            return {"embeddings": [[0.1]]}
    monkeypatch.setattr(client.requests, "post", lambda url, json, timeout: sent.append(json) or Response())
    assert client.EmbeddingClient().embed_batch(["document"]) == [[0.1]]
    assert sent[0]["texts"] == ["passage: document"]
