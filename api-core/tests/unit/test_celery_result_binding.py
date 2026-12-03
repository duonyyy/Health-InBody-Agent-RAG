"""Result polling in executor threads must use the configured Core Celery app."""
from concurrent.futures import ThreadPoolExecutor

from celery import Celery

from bodywise_core.api.dependencies import get_async_result_cls
from bodywise_core.jobs.tasks import celery_app


def test_polling_factory_ignores_unrelated_thread_local_celery_app():
    factory = get_async_result_cls()
    def other_thread():
        unrelated = Celery("unrelated-test-app", backend="cache+memory://", set_as_current=True)
        try:
            result = factory("synthetic-read-only-result")
            return result.app
        finally:
            unrelated.close()
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(other_thread).result() is celery_app
