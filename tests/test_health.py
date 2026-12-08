from secrets import token_urlsafe
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app import main


@pytest.fixture(autouse=True)
def clear_database_environment(monkeypatch):
    for field in Settings.model_fields:
        if field.startswith("db_"):
            monkeypatch.delenv(field.upper(), raising=False)


@pytest.mark.parametrize("path", ["/api/v1/health", "/health"])
def test_health(path, monkeypatch):
    monkeypatch.setenv("APP_NAME", "test-service")
    monkeypatch.setenv("APP_VERSION", "2.0.0")
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("HTTP_PORT", "8081")
    settings = Settings(_env_file=None)
    assert settings.app_env == "testing"
    assert settings.http_port == 8081

    with TestClient(main.create_app(settings)) as client:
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


@pytest.mark.parametrize("path", ["/api/v1/health", "/health"])
def test_health_checks_database_on_every_request(path, monkeypatch):
    class Pool:
        closed = False

        def close(self):
            self.closed = True

    pool = Pool()
    availability = iter([True, False, True])

    def check_database(active_pool):
        assert active_pool is pool
        return next(availability)

    monkeypatch.setattr(main, "connect_database", lambda settings: pool)
    monkeypatch.setattr(main, "database_is_available", check_database)
    settings = Settings(
        _env_file=None, db_host="db", db_user="test", db_password="test", db_name="test",
        jwt_secret=token_urlsafe(48),
    )

    with TestClient(main.create_app(settings)) as client:
        for code, status in [(200, "UP"), (503, "DOWN"), (200, "UP")]:
            response = client.get(path)
            assert response.status_code == code
            assert response.headers["Content-Type"] == "application/json"
            assert UUID(response.headers["X-Request-ID"]).version == 4
            body = response.json()
            uptime = body.pop("uptime_seconds")
            assert type(uptime) is int and uptime >= 0
            assert body == {
                "service": settings.app_name,
                "version": settings.app_version,
                "status": status,
                "database": status,
            }
    assert pool.closed


def test_incomplete_database_settings(monkeypatch):
    monkeypatch.setenv("DB_HOST", "db")
    with pytest.raises(ValidationError, match="DB_USER, DB_PASSWORD, DB_NAME"):
        Settings(_env_file=None)
