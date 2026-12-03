"""api-core/tests/unit/test_phase03_deadline_and_load.py: tests grouped by execution owner; original assertions retained."""
import time
from types import SimpleNamespace
import pytest
from bodywise_agent.agents import composer, graph
from bodywise_shared.runtime import cache as cache_mod
from bodywise_shared.runtime import execution as exec_mod
from bodywise_shared.runtime.budget import BudgetExhaustedError
from bodywise_agent.harness.layers.retry import retryable_llm_error
from bodywise_agent.integrations import tavily as tavily_mod
from bodywise_agent.llm import client as llm_client
from bodywise_agent.llm import embedding as embedding_mod
from bodywise_agent.rag import rerank as rerank_mod
from bodywise_agent.rag.qdrant import client as qdrant_mod

@pytest.fixture(autouse=True)
def _reset_phase3_runtime(monkeypatch):
    """Ensure clean lanes, rate limits, and non-blocking cache for every test."""
    exec_mod.reset_lanes(wait=False)
    monkeypatch.setattr(cache_mod, "get_redis_client", lambda *a, **k: None)
    yield
    exec_mod.reset_lanes(wait=False)

def test_openai_chat_passes_timeout_disables_sdk_retries_and_honors_wall_time(monkeypatch):
    init_calls = []
    options_calls = []
    create_calls = []

    class FakeCompletions:
        def create(self, **kwargs):
            create_calls.append(kwargs)
            timeout = kwargs.get("timeout")
            assert timeout is not None and 0 < timeout <= 0.12
            # Simulate a slow upstream that respects transport timeout.
            time.sleep(min(timeout, 0.08))
            raise TimeoutError("simulated openai transport timeout")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            init_calls.append(kwargs)
            self.chat = SimpleNamespace(completions=FakeCompletions())

        def with_options(self, **kwargs):
            options_calls.append(kwargs)
            return self

    monkeypatch.setattr(llm_client, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(llm_client, "OPENAI_API_KEY", "sk-synthetic")
    monkeypatch.setattr(llm_client, "OPENAI_MODEL", "synthetic-model")
    monkeypatch.setattr(
        llm_client,
        "get_openai_client",
        lambda timeout=None, max_retries=0: FakeOpenAI(timeout=timeout, max_retries=max_retries),
    )

    t0 = time.monotonic()
    with pytest.raises(TimeoutError):
        llm_client.openai_chat_complete([{"role": "user", "content": "hi"}], timeout=0.10)
    elapsed = time.monotonic() - t0

    assert len(init_calls) == 1
    assert init_calls[0]["max_retries"] == 0
    assert 0 < init_calls[0]["timeout"] <= 0.10
    assert len(options_calls) == 1
    assert options_calls[0]["max_retries"] == 0
    assert 0 < options_calls[0]["timeout"] <= 0.10
    assert len(create_calls) == 1
    assert 0 < create_calls[0]["timeout"] <= 0.10
    assert elapsed < 0.35

def test_custom_provider_uses_remaining_timeout_instead_of_global_llm_timeout(monkeypatch):
    captured = []

    def fake_post(url, **kwargs):
        captured.append(kwargs.get("timeout"))
        timeout = kwargs.get("timeout")
        assert timeout is not None and timeout <= 0.15
        time.sleep(min(timeout, 0.05))
        raise TimeoutError("simulated custom provider timeout")

    monkeypatch.setattr(llm_client, "LLM_PROVIDER", "custom")
    monkeypatch.setattr(llm_client, "VIETNAMESE_LLM_API_URL", "http://127.0.0.1:9999/v1/chat")
    monkeypatch.setattr(llm_client, "OPENAI_API_KEY", None)
    monkeypatch.setattr(llm_client.requests, "post", fake_post)

    t0 = time.monotonic()
    with pytest.raises(TimeoutError):
        llm_client.openai_chat_complete([{"role": "user", "content": "hi"}], timeout=0.12)
    elapsed = time.monotonic() - t0

    assert len(captured) == 1
    assert 0 < captured[0] <= 0.12
    assert elapsed < 0.30

def test_fallback_skips_when_primary_exhausts_budget_and_shares_remaining_when_available(monkeypatch):
    fallback_timeouts = []

    class FakeCompletions:
        def create(self, **kwargs):
            fallback_timeouts.append(kwargs.get("timeout"))
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="fallback ok"))])

    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))

    monkeypatch.setattr(llm_client, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(llm_client, "OLLAMA_MODEL", "synthetic-ollama")
    monkeypatch.setattr(llm_client, "OPENAI_API_KEY", "sk-synthetic")
    monkeypatch.setattr(llm_client, "OPENAI_MODEL", "synthetic-openai")
    monkeypatch.setattr(llm_client, "get_openai_client", lambda *a, **k: fake_openai)

    # Case 1: primary burns > full budget -> fallback MUST NOT be called.
    def burn_all(url, **kwargs):
        time.sleep(0.12)
        raise ConnectionError("primary failed late")

    monkeypatch.setattr(llm_client.requests, "post", burn_all)
    with pytest.raises(BudgetExhaustedError):
        llm_client.openai_chat_complete([{"role": "user", "content": "hi"}], timeout=0.10)
    assert fallback_timeouts == []

    # Case 2: primary burns ~0.12s of 0.45s budget -> fallback receives <= remaining (~0.33s), not 0.45s!
    def burn_partial(url, **kwargs):
        time.sleep(0.12)
        raise ConnectionError("primary failed early")

    monkeypatch.setattr(llm_client.requests, "post", burn_partial)
    answer = llm_client.openai_chat_complete([{"role": "user", "content": "hi"}], timeout=0.45)
    assert answer == "fallback ok"
    assert len(fallback_timeouts) == 1
    assert 0.05 <= fallback_timeouts[0] < 0.36

def test_composer_retry_shares_deadline_and_never_retries_auth_or_validation_errors(monkeypatch):
    # Non-retryable classification checks
    class AuthenticationError(Exception):
        status_code = 401

    class BadRequestError(Exception):
        status_code = 400

    assert not retryable_llm_error(AuthenticationError("invalid api key"))
    assert not retryable_llm_error(BadRequestError("bad payload"))
    assert not retryable_llm_error(BudgetExhaustedError("expired"))
    assert not retryable_llm_error(PermissionError("forbidden"))
    assert retryable_llm_error(TimeoutError("socket timed out"))
    assert retryable_llm_error(ConnectionError("reset"))

    # Retry within tight shared budget: attempt 1 consumes almost all budget -> attempt 2 NOT dispatched!
    timeouts = []

    def slow_fail(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        time.sleep(0.28)
        raise TimeoutError("transient timeout")

    monkeypatch.setattr(graph, "openai_chat_complete", slow_fail)
    monkeypatch.setattr(composer, "AGENT_RETRY_BACKOFF_SECONDS", 0.05)

    t0 = time.monotonic()
    state = {
        "question": "Gợi ý dinh dưỡng",
        "selected_agents": [graph.NUTRITION_AGENT],
        "deadline_monotonic": time.monotonic() + 0.55,
        "retrieved_docs": [],
        "evidence": [],
        "tool_results": [],
        "safety_result": {"risk_level": "low"},
        "agent_trace": [],
        "errors": [],
        "limitations": [],
    }
    result = graph.response_composer_agent(state)
    elapsed = time.monotonic() - t0

    assert len(timeouts) == 1
    assert timeouts[0] < 0.45
    assert elapsed < 0.65
    assert any("deadline" in err.lower() for err in result["errors"])

def test_remaining_budget_decreases_across_stages_and_skips_exhausted_downstream(monkeypatch):
    stage_calls = []

    def fake_search(query, **kwargs):
        stage_calls.append(("search", kwargs.get("embedding_timeout"), kwargs.get("deadline_monotonic")))
        return [{"doc_id": "d1", "content": "BMI là chỉ số khối cơ thể.", "source": "s1"}]

    def fake_rerank(docs, query, **kwargs):
        stage_calls.append(("rerank", kwargs.get("timeout"), kwargs.get("deadline_monotonic")))
        return docs

    def fake_tavily(query, **kwargs):
        stage_calls.append(("tavily", kwargs.get("timeout"), kwargs.get("deadline_monotonic")))
        return "web ok"

    monkeypatch.setattr(graph, "hybrid_search", fake_search)
    monkeypatch.setattr(graph, "rerank_documents", fake_rerank)
    monkeypatch.setattr(graph, "tavily_search_health", fake_tavily)

    # Tight deadline (16s total, composer reserve = 15s -> 1s left for web/rerank, 0 for embedding since reserve=20s)
    state = {
        "question": "BMI mới nhất 2026 là gì?",
        "selected_agents": [graph.RAG_AGENT, graph.WEB_SEARCH_AGENT],
        "selected_capabilities": [graph.RAG_AGENT, graph.WEB_SEARCH_AGENT],
        "deadline_monotonic": time.monotonic() + 16.0,
        "retrieved_docs": [],
        "evidence": [],
        "tool_results": [],
        "safety_result": {"risk_level": "low"},
        "agent_trace": [],
        "errors": [],
        "limitations": [],
    }
    state = graph.rag_agent(state)
    state = graph.web_search_agent(state)

    # Search was skipped because remaining (16s) <= composer(15s) + qdrant(5s) = 20s
    assert not any(name == "search" for name, _, _ in stage_calls)
    # Web search ran with <= 1.0s (16s - 15s composer reserve)
    web_calls = [item for item in stage_calls if item[0] == "tavily"]
    assert len(web_calls) == 1
    assert 0 < web_calls[0][1] <= 1.1

    # Already exhausted deadline: web search MUST NOT call Tavily at all.
    stage_calls.clear()
    exhausted_state = {
        "question": "Tin mới nhất 2026",
        "selected_agents": [graph.WEB_SEARCH_AGENT],
        "deadline_monotonic": time.monotonic() + 0.5,  # well below 15s composer reserve
        "tool_results": [],
        "agent_trace": [],
        "errors": [],
    }
    graph.web_search_agent(exhausted_state)
    assert stage_calls == []
    assert any("deadline" in err.lower() for err in exhausted_state["errors"])

def test_embedding_lazy_init_never_calls_unbudgeted_health_probe(monkeypatch):
    monkeypatch.setattr(embedding_mod, "_embedding_service", None)

    def forbidden_get(*args, **kwargs):
        raise AssertionError("Lazy embedding init must not invoke unbudgeted /health probe")

    post_timeouts = []

    class FakeResp:
        status_code = 200

        def json(self):
            return {"embeddings": [[0.1, 0.2]], "processing_time": 0.01}

    def fake_post(url, **kwargs):
        post_timeouts.append(kwargs.get("timeout"))
        return FakeResp()

    monkeypatch.setattr(embedding_mod.requests, "get", forbidden_get)
    monkeypatch.setattr(embedding_mod.requests, "post", fake_post)

    vector = embedding_mod.get_custom_embedding(
        "BMI là gì?",
        timeout=0.35,
        deadline_monotonic=time.monotonic() + 0.25,
    )
    assert vector == [0.1, 0.2]
    assert len(post_timeouts) == 1
    assert 0 < post_timeouts[0] <= 0.25

    # Expired deadline must not call requests.post at all.
    post_timeouts.clear()
    with pytest.raises(BudgetExhaustedError):
        embedding_mod.get_custom_embedding(
            "BMI là gì?",
            deadline_monotonic=time.monotonic() - 0.1,
        )
    assert post_timeouts == []

def test_qdrant_search_never_rounds_small_budget_up_above_remaining(monkeypatch):
    qdrant_calls = []

    class FakeSearchClient:
        def search(self, **kwargs):
            qdrant_calls.append(kwargs.get("timeout"))
            return []

    monkeypatch.setattr(qdrant_mod, "search_client", FakeSearchClient())

    # 0.4s remaining < 1.0s integer floor -> must skip, NOT round up to 1s!
    with pytest.raises(BudgetExhaustedError):
        qdrant_mod.search_vector(
            "test_col",
            [0.1, 0.2],
            deadline_monotonic=time.monotonic() + 0.4,
            raise_on_timeout=True,
        )
    assert qdrant_calls == []

    # 2.8s remaining -> floor to 2s (never 3s!)
    qdrant_mod.search_vector(
        "test_col",
        [0.1, 0.2],
        deadline_monotonic=time.monotonic() + 2.8,
    )
    assert qdrant_calls == [2]

def test_rerank_and_tavily_skip_external_calls_when_budget_exhausted(monkeypatch):
    cohere_called = []
    monkeypatch.setattr(rerank_mod, "COHERE_API_KEY", "fake-key")
    monkeypatch.setattr(
        rerank_mod,
        "_get_cohere_client",
        lambda timeout=None: cohere_called.append(timeout) or SimpleNamespace(
            rerank=lambda **kw: SimpleNamespace(results=[])
        ),
    )
    docs = [{"doc_id": "1", "content": "BMI và PBF", "content_type": "inbody_metric"}]

    # Exhausted deadline -> Cohere not called, local heuristic returns result immediately.
    ranked = rerank_mod.rerank_documents(docs, "BMI", top_n=1, deadline_monotonic=time.monotonic() + 0.05)
    assert len(ranked) == 1
    assert cohere_called == []

    # Tavily exhausted deadline -> client not even requested.
    tavily_called = []
    monkeypatch.setattr(tavily_mod, "_get_tavily_client", lambda: tavily_called.append(1) or None)
    res = tavily_mod.tavily_search("BMI", deadline_monotonic=time.monotonic() + 0.05)
    assert "timeout:" in res["error"]
    assert tavily_called == []
