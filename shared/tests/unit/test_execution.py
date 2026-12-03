"""api-core/tests/unit/test_phase03_deadline_and_load.py: tests grouped by execution owner; original assertions retained."""
import asyncio
import threading
import pytest
from bodywise_shared.runtime import cache as cache_mod
from bodywise_shared.runtime import execution as exec_mod
from bodywise_shared.runtime.budget import BudgetExhaustedError, RequestBudget

@pytest.fixture(autouse=True)
def _reset_phase3_runtime(monkeypatch):
    """Ensure clean lanes, rate limits, and non-blocking cache for every test."""
    exec_mod.reset_lanes(wait=False)
    monkeypatch.setattr(cache_mod, "get_redis_client", lambda *a, **k: None)
    yield
    exec_mod.reset_lanes(wait=False)

def test_bounded_lane_concurrency_queue_and_abandoned_worker_accounting():
    lane = exec_mod.BoundedWorkLane(
        "test-abandon",
        max_concurrency=1,
        max_queue=0,
        queue_timeout_seconds=0.5,
    )
    started = threading.Event()
    release_worker = threading.Event()
    active_observed = 0
    max_active_observed = 0
    lock = threading.Lock()

    def blocking_work():
        nonlocal active_observed, max_active_observed
        with lock:
            active_observed += 1
            max_active_observed = max(max_active_observed, active_observed)
        started.set()
        release_worker.wait(timeout=2.0)
        with lock:
            active_observed -= 1
        return "done"

    async def scenario():
        # 1. Request 1 times out at HTTP budget while thread is STILL blocked.
        with pytest.raises(BudgetExhaustedError):
            await lane.run(blocking_work, budget=RequestBudget.start(0.06))

        assert started.is_set()
        stats_during = lane.stats()
        assert stats_during["active"] == 1
        assert stats_during["abandoned"] == 1

        # 2. Request 2 arrives while thread 1 is still running -> MUST be rejected (not spawn thread 2!).
        with pytest.raises(exec_mod.CapacityExceededError):
            await lane.run(blocking_work, budget=RequestBudget.start(0.5))
        assert max_active_observed == 1

        # 3. Release thread 1 -> permit is released exactly once; Request 3 succeeds cleanly.
        release_worker.set()
        for _ in range(40):
            if lane.stats()["active"] == 0:
                break
            await asyncio.sleep(0.01)

        stats_after = lane.stats()
        assert stats_after["active"] == 0
        assert stats_after["abandoned"] == 0

        res = await lane.run(lambda: "recovered", budget=RequestBudget.start(1.0))
        assert res == "recovered"
        assert lane.stats()["active"] == 0

    try:
        asyncio.run(scenario())
    finally:
        release_worker.set()
        lane.shutdown(wait=True)

def test_bounded_lane_client_cancellation_does_not_leak_permits():
    lane = exec_mod.BoundedWorkLane(
        "test-cancel",
        max_concurrency=1,
        max_queue=1,
        queue_timeout_seconds=1.0,
    )
    started = threading.Event()
    finish = threading.Event()

    def slow_job():
        started.set()
        finish.wait(timeout=2.0)
        return "ok"

    async def scenario():
        task = asyncio.create_task(lane.run(slow_job, budget=RequestBudget.start(5.0)))
        for _ in range(50):
            if started.is_set():
                break
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        # Still holding permit while thread is running
        assert lane.stats()["active"] == 1
        assert lane.stats()["abandoned"] == 1

        finish.set()
        for _ in range(50):
            if lane.stats()["active"] == 0:
                break
            await asyncio.sleep(0.01)

        assert lane.stats()["active"] == 0
        assert lane.stats()["abandoned"] == 0
        assert await lane.run(lambda: "after-cancel", budget=RequestBudget.start(1.0)) == "after-cancel"

    try:
        asyncio.run(scenario())
    finally:
        finish.set()
        lane.shutdown(wait=True)
