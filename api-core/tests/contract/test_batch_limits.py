"""api-core/tests/unit/test_shared_batch_limits.py: tests grouped by execution owner; original assertions retained."""
import os
from unittest.mock import patch

def test_both_http_boundaries_use_shared_validator():
    from bodywise_core.api import corpus as core
    with patch.dict(os.environ):
        from bodywise_agent import corpus as agent
    from bodywise_shared.batch_limits import validate_index_batch_limits
    assert core.validate_index_batch_limits is validate_index_batch_limits
    assert agent.validate_index_batch_limits is validate_index_batch_limits

def test_both_apps_map_limit_error_to_422():
    from bodywise_core.api.app import app as core
    with patch.dict(os.environ):
        from bodywise_agent.app import app as agent
    from bodywise_shared.batch_limits import IndexBatchLimitError
    from fastapi.testclient import TestClient
    from fastapi import FastAPI
    for app in (core, agent):
        probe = FastAPI()
        probe.add_exception_handler(IndexBatchLimitError, app.exception_handlers[IndexBatchLimitError])
        @probe.get("/")
        def reject():
            raise IndexBatchLimitError("Synthetic limit")
        response = TestClient(probe).get("/")
        assert response.status_code == 422
        assert response.json()["detail"] == "Synthetic limit"
