"""Celery/background tasks cho Health/InBody Agent RAG."""
import logging
import os
import time
from typing import Optional

try:
    from celery import Celery

    from bodywise_core.config import (
        DEFAULT_CELERY_BROKER_URL,
        DEFAULT_CELERY_RESULT_BACKEND,
    )

    celery_app = Celery(
        "health_inbody_tasks",
        broker=DEFAULT_CELERY_BROKER_URL,
        backend=DEFAULT_CELERY_RESULT_BACKEND,
    )
    shared_task = celery_app.task
    celery_app.conf.result_expires = 3600
    celery_app.conf.beat_schedule = {"memory-retention-daily": {
        "task": "jobs.tasks.purge_memory", "schedule": 86400.0,
    }}
except Exception:

    celery_app = None

    def shared_task(*args, **kwargs):
        def decorator(func):
            return func

        return decorator

logger = logging.getLogger(__name__)

def get_task_result(task_id: str):
    """Use this process's configured app even from an executor thread."""
    if celery_app is None:
        raise RuntimeError("Celery result backend unavailable")
    return celery_app.AsyncResult(task_id)


CELERY_TASK_SOFT_TIME_LIMIT = max(
    5, min(55, int(os.getenv("CELERY_TASK_SOFT_TIME_LIMIT_SECONDS", "50")))
)
CELERY_TASK_TIME_LIMIT = max(
    CELERY_TASK_SOFT_TIME_LIMIT + 5,
    min(60, int(os.getenv("CELERY_TASK_TIME_LIMIT_SECONDS", "60"))),
)


@shared_task(
    name="jobs.tasks.llm_handle_message",
    soft_time_limit=CELERY_TASK_SOFT_TIME_LIMIT,
    time_limit=CELERY_TASK_TIME_LIMIT,
)
def llm_handle_message(
    bot_id,
    user_id,
    question,
    conversation_id=None,
    task_id=None,
    deadline_epoch: Optional[float] = None,
):
    """
    Main handler cho Health/InBody Multi-Agent RAG chat.

    Recheck persisted task ownership and use bounded PostgreSQL history.
    Honors shared queue+worker deadline when deadline_epoch is provided.
    """
    logger.info("Start Health/InBody message handling bot_id=%s task_id=%s", bot_id, task_id)
    from bodywise_core.config import AGENT_MAX_REQUEST_TIMEOUT_SECONDS, AGENT_REQUEST_TIMEOUT_SECONDS
    from bodywise_core.memory.chat import run_chat
    from bodywise_core.memory.store import (
        get_task_if_completed,
        mark_task_completed,
        mark_task_failed,
        mark_task_processing,
        require_task_owner,
    )
    if task_id:
        require_task_owner(user_id, task_id)
        # Idempotency guard: nếu task đã hoàn tất trước đó (do duplicate message delivery)
        cached_result = get_task_if_completed(user_id, task_id)
        if cached_result is not None:
            logger.info("Idempotency guard hit: task %s already completed, returning cached result", task_id)
            return cached_result
        if not mark_task_processing(user_id, task_id):
            # Ignore prevents this duplicate from replacing the result of the owner.
            from celery.exceptions import Ignore
            raise Ignore()

    worker_budget = min(AGENT_REQUEST_TIMEOUT_SECONDS, AGENT_MAX_REQUEST_TIMEOUT_SECONDS, float(CELERY_TASK_SOFT_TIME_LIMIT))
    if deadline_epoch is not None:
        remaining = max(0.0, float(deadline_epoch) - time.time())
        worker_budget = min(worker_budget, remaining)
    deadline_monotonic = time.monotonic() + worker_budget

    try:
        result = run_chat(
            question,
            user_id,
            conversation_id,
            bot_id=bot_id,
            deadline_monotonic=deadline_monotonic,
        )
        if task_id:
            mark_task_completed(user_id, task_id, result)
        return result
    except Exception as exc:
        if task_id:
            try:
                mark_task_failed(user_id, task_id, str(exc))
            except Exception:
                pass
        raise


@shared_task(name="jobs.tasks.purge_memory")
def purge_memory():
    from bodywise_core.memory.store import purge_expired
    return purge_expired()
