"""Explicit Core-Agent contract transport; both packages must be installed."""
import os
import pytest


@pytest.fixture
def agent_http(monkeypatch):
    """In-process HTTP transport for contract tests, with isolated Agent lanes.

    Actual loopback HTTP is covered by test_core_agent_boundary separately.
    """
    from unittest.mock import patch
    import importlib
    import requests
    from fastapi.testclient import TestClient
    from bodywise_shared.runtime.execution import BoundedWorkLane
    with patch.dict(os.environ):
        service = importlib.import_module("bodywise_agent.app")
    from bodywise_agent import corpus, operations
    from bodywise_core.services import runtime_gateway, agent_gateway
    monkeypatch.setenv("AGENT_SERVICE_KEY", "synthetic-contract-key-12345678901234567890")
    lanes = {}
    def lane(name):
        if name not in lanes:
            lanes[name] = BoundedWorkLane("agent_test_" + name, max_concurrency=4,
                                         max_queue=4, queue_timeout_seconds=1)
        return lanes[name]
    monkeypatch.setattr(corpus, "get_lane", lane)
    monkeypatch.setattr(operations, "get_lane", lane)
    client = TestClient(service.app)
    class Session:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def post(self, url, *, json, headers, **kwargs):
            path = "/internal/v1/" + url.split("/internal/v1/", 1)[1]
            response = client.post(path, json=json, headers=headers)
            adapted = requests.Response()
            adapted.status_code = response.status_code
            adapted._content = response.content
            adapted.headers.update(response.headers)
            return adapted
    monkeypatch.setattr(runtime_gateway, "create_pooled_session", Session)
    monkeypatch.setattr(agent_gateway, "create_pooled_session", Session)
    yield service
    client.close()
    for item in lanes.values():
        item.shutdown(wait=True)
