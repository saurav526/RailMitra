"""Unit tests for the health check endpoint."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_health_ok() -> None:
    """Health endpoint returns 200 when Postgres and Redis are up."""
    with (
        patch("app.api.v1.health.check_db_connection", new=AsyncMock(return_value=True)),
        patch("app.api.v1.health.check_redis_connection", new=AsyncMock(return_value=True)),
    ):
        client = TestClient(app)
        resp = client.get("/api/v1/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["services"] == {"postgres": "up", "redis": "up"}


def test_health_degraded() -> None:
    """Health endpoint returns 503 when a backing service is down."""
    with (
        patch("app.api.v1.health.check_db_connection", new=AsyncMock(return_value=True)),
        patch("app.api.v1.health.check_redis_connection", new=AsyncMock(return_value=False)),
    ):
        client = TestClient(app)
        resp = client.get("/api/v1/health")

    assert resp.status_code == 503
    data = resp.json()
    assert data["status"] == "degraded"
    assert data["services"] == {"postgres": "up", "redis": "down"}
