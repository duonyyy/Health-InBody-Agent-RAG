"""api-core/tests/unit/test_phase03_deadline_and_load.py: tests grouped by execution owner; original assertions retained."""
import asyncio
import time
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from bodywise_core.api import app as api_app
from bodywise_shared.runtime import cache as cache_mod
from bodywise_shared.runtime import execution as exec_mod
from bodywise_core.runtime import rate_limit as rl_mod
from bodywise_core.jobs import tasks as tasks_mod
from bodywise_core.memory import chat as chat_mod
from bodywise_core.persistence import personalization_service as profiles

@pytest.fixture(autouse=True)
def _reset_phase3_runtime(monkeypatch):
    """Ensure clean lanes, rate limits, and non-blocking cache for every test."""
    exec_mod.reset_lanes(wait=False)
    rl_mod.reset_local_rate_limits()
    monkeypatch.setattr(cache_mod, "get_redis_client", lambda *a, **k: None)
    monkeypatch.setattr(rl_mod, "get_redis_client", lambda *a, **k: None)
    yield
    exec_mod.reset_lanes(wait=False)
    rl_mod.reset_local_rate_limits()

def test_celery_task_aborts_immediately_when_queue_deadline_expired(monkeypatch):
    monkeypatch.setattr(
        chat_mod,
        "execute_remote_agent",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("graph must not run after queue expiry")),
    )
    monkeypatch.setattr(
        profiles,
        "safe_build_confirmed_context",
        lambda subject: {"available": False, "reason": "no_profile", "provenance": []},
    )
    execute = getattr(tasks_mod.llm_handle_message, "run", tasks_mod.llm_handle_message)
    result = execute(
        "health-inbody-agent",
        "alice",
        "Giải thích BMI giúp tôi",
        None,
        None,
        deadline_epoch=time.time() - 5.0,
    )
    assert result["status"] == "degraded"
    assert any("deadline" in err.lower() for err in result["errors"])

def test_slow_search_and_summarize_do_not_block_event_loop(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "development")

    def slow_search(*args, **kwargs):
        time.sleep(0.22)
        return [{"doc_id": "d1", "content": "BMI"}]

    def slow_summary(*args, **kwargs):
        time.sleep(0.22)
        return "Tóm tắt ngắn."

    monkeypatch.setattr(api_app, "hybrid_search", slow_search)
    monkeypatch.setattr(api_app, "summarize_text", slow_summary)

    async def measure(coro_fn):
        timer_ms = None
        t0 = time.perf_counter()

        async def timer():
            nonlocal timer_ms
            await asyncio.sleep(0.015)
            timer_ms = (time.perf_counter() - t0) * 1000.0

        t_timer = asyncio.create_task(timer())
        await asyncio.sleep(0)
        res = await coro_fn()
        await t_timer
        return res, timer_ms

    fake_req = SimpleNamespace(
        headers={},
        state=SimpleNamespace(),
        client=SimpleNamespace(host="127.0.0.1"),
    )

    search_res, search_timer_ms = asyncio.run(
        measure(lambda: api_app.search_endpoint(api_app.SearchRequest(query="bmi", limit=3, use_rerank=False), fake_req))
    )
    assert len(search_res["results"]) == 1
    assert search_timer_ms < 100.0

    sum_res, sum_timer_ms = asyncio.run(
        measure(lambda: api_app.summarize_endpoint(api_app.SummaryRequest(text="Nội dung InBody mẫu."), fake_req))
    )
    assert sum_res["summary"] == "Tóm tắt ngắn."
    assert sum_timer_ms < 100.0

def test_input_bounds_and_production_auth_reject_before_provider(monkeypatch):
    provider_calls = []
    monkeypatch.setattr(api_app, "hybrid_search", lambda *a, **k: provider_calls.append("search") or [])
    monkeypatch.setattr(api_app, "summarize_text", lambda *a, **k: provider_calls.append("sum") or "ok")
    client = TestClient(api_app.app)

    # Production mode: unauthenticated /search and /summarize must return 401 before provider.
    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("ALLOW_PUBLIC_EXPENSIVE_ENDPOINTS", "false")
    assert client.post("/search", json={"query": "BMI là gì?"}).status_code == 401
    assert client.post("/summarize", json={"text": "Báo cáo InBody mẫu."}).status_code == 401
    assert provider_calls == []

    # Development mode: input length & whitespace caps reject with 422 before provider.
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("SEARCH_MAX_QUERY_CHARS", "50")
    monkeypatch.setenv("SUMMARIZE_MAX_TEXT_CHARS", "100")
    assert client.post("/search", json={"query": "   "}).status_code == 422
    assert client.post("/search", json={"query": "a" * 51}).status_code == 422
    assert client.post("/summarize", json={"text": "   "}).status_code == 422
    assert client.post("/summarize", json={"text": "x" * 101}).status_code == 422
    assert provider_calls == []

def test_rate_limit_atomic_lua_deployment_scope_and_production_fail_closed(monkeypatch):
    # 1. Atomic Redis Lua path (deployment scope)
    eval_calls = []

    class FakeRedis:
        def __init__(self):
            self.counts = {}

        def eval(self, script, numkeys, key, window):
            eval_calls.append((numkeys, key, window))
            self.counts[key] = self.counts.get(key, 0) + 1
            return [self.counts[key], window]

    fake_redis = FakeRedis()
    monkeypatch.setenv("AUTH_MODE", "production")
    d1 = rl_mod.enforce_rate_limit(bucket="search", identifier="user:alice", limit=2, window_seconds=60, redis_client=fake_redis)
    d2 = rl_mod.enforce_rate_limit(bucket="search", identifier="user:alice", limit=2, window_seconds=60, redis_client=fake_redis)
    assert d1.scope == "deployment" and d2.count == 2
    assert len(eval_calls) == 2
    with pytest.raises(rl_mod.RateLimitExceededError) as exc_info:
        rl_mod.enforce_rate_limit(bucket="search", identifier="user:alice", limit=2, window_seconds=60, redis_client=fake_redis)
    assert exc_info.value.scope == "deployment"

    # 2. Production fail-closed when Valkey is offline
    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("RATE_LIMIT_FAIL_CLOSED_IN_PRODUCTION", "true")
    with pytest.raises(rl_mod.RateLimiterUnavailableError):
        rl_mod.enforce_rate_limit(bucket="search", identifier="user:alice", limit=5, window_seconds=60)

    # 3. Development per-process fallback still enforces rate limit
    monkeypatch.setenv("AUTH_MODE", "development")
    d_dev = rl_mod.enforce_rate_limit(bucket="search", identifier="user:bob", limit=1, window_seconds=60)
    assert d_dev.scope == "per_process"
    with pytest.raises(rl_mod.RateLimitExceededError):
        rl_mod.enforce_rate_limit(bucket="search", identifier="user:bob", limit=1, window_seconds=60)
