"""Readiness must reject a DB that can authenticate but cannot dispatch chat."""
from types import SimpleNamespace
import time

import pytest

from bodywise_core.api import app as api


@pytest.mark.parametrize("missing_task_schema", [True, False])
def test_readiness_checks_task_schema_before_advertising_ready(monkeypatch, missing_task_schema):
    statements = []
    class Connection:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def execute(self, statement):
            query = str(statement)
            statements.append(query)
            if missing_task_schema and "FROM chat_tasks" in query:
                raise RuntimeError("synthetic missing task columns")
    monkeypatch.setattr(api, "database_engine", SimpleNamespace(connect=Connection))
    monkeypatch.setattr(api, "get_redis_client", lambda: SimpleNamespace(ping=lambda: True))
    monkeypatch.delenv("AGENT_SERVICE_KEY", raising=False)
    result = api._readiness_report(time.monotonic() + 5)
    assert any("FROM chat_tasks" in statement for statement in statements)
    assert result["dependencies"]["chat_task_schema"] is not missing_task_schema
    if missing_task_schema:
        assert result["status"] == "degraded"
