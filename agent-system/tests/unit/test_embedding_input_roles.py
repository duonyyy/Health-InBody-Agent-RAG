"""api-core/tests/unit/test_embedding_input_roles.py: tests grouped by execution owner; original assertions retained."""


def test_query_and_passage_prefixes_reach_embedding_service(monkeypatch):
    from bodywise_agent.llm import client
    from bodywise_agent.rag import search

    monkeypatch.setenv("EMBEDDING_QUERY_PREFIX", "query: ")
    monkeypatch.setenv("EMBEDDING_PASSAGE_PREFIX", "passage: ")
    seen = []
    monkeypatch.setattr(client, "get_custom_embedding", lambda text, **kwargs: seen.append(text) or [0.1])

    assert client.get_embedding(["first", "second"]) == [0.1]
    assert search._get_embedding("question") == [0.1]
    assert seen == [["passage: first", "passage: second"], "query: question"]

def test_embedding_prefixes_affect_release_fingerprint(monkeypatch):
    from bodywise_agent.rag.corpus_lifecycle import current_embedding_config

    monkeypatch.delenv("EMBEDDING_QUERY_PREFIX", raising=False)
    monkeypatch.delenv("EMBEDDING_PASSAGE_PREFIX", raising=False)
    old = current_embedding_config(vector_size=384, model_identifier="test")
    monkeypatch.setenv("EMBEDDING_QUERY_PREFIX", "query: ")
    monkeypatch.setenv("EMBEDDING_PASSAGE_PREFIX", "passage: ")
    new = current_embedding_config(vector_size=384, model_identifier="test")
    assert old["fingerprint"] != new["fingerprint"]
