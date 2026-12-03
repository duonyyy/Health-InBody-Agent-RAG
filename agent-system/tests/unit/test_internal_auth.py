"""Every AI operation requires the Core service identity, including corpus writes."""
import pytest
from fastapi.testclient import TestClient
from bodywise_agent.app import app


@pytest.mark.parametrize("operation", ["answer", "search", "summarize", "tools/bmi", "tools/pbf",
    "tools/visceral-fat", "tools/nutrition", "tools/training", "collection/create",
    "document/create", "documents/index", "data/import"])
def test_internal_route_rejects_missing_or_wrong_key(monkeypatch, operation):
    monkeypatch.setenv("AGENT_SERVICE_KEY", "synthetic-private-service-key-1234567890")
    client = TestClient(app)
    for headers in ({}, {"X-Agent-Service-Key": "wrong"}):
        assert client.post("/internal/v1/" + operation, json={}, headers=headers).status_code == 401


def test_nonfinite_or_excessive_timeout_rejected(monkeypatch):
    monkeypatch.setenv("AGENT_SERVICE_KEY", "synthetic-private-service-key-1234567890")
    for value in ("nan", "inf", "-1", "56"):
        response = TestClient(app).post("/internal/v1/tools/bmi", json={"weight_kg":72,"height_cm":170},
            headers={"X-Agent-Service-Key": "synthetic-private-service-key-1234567890",
                     "X-Request-Timeout-Seconds": value})
        assert response.status_code == 422
