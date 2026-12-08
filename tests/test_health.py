from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.mark.parametrize("path", ["/api/v1/health", "/health"])
def test_health(path, monkeypatch):
    monkeypatch.setenv("APP_NAME", "test-service")
    monkeypatch.setenv("APP_VERSION", "2.0.0")
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("HTTP_PORT", "8081")
    settings = Settings()
    assert settings.app_env == "testing"
    assert settings.http_port == 8081

    with TestClient(create_app(settings)) as client:
        response = client.get(path)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/json"
    assert UUID(response.headers["X-Request-ID"]).version == 4
    body = response.json()
    uptime = body.pop("uptime_seconds")
    assert type(uptime) is int and uptime >= 0
    assert body == {
        "service": "test-service",
        "version": "2.0.0",
        "status": "UP",
        "database": "NOT_CONFIGURED",
    }
