from collections.abc import Callable
from time import monotonic
from typing import Literal

from app.domain.health import Health


class HealthService:
    def __init__(
        self, service: str, version: str, check_database: Callable[[], bool] | None = None
    ) -> None:
        self._service = service
        self._version = version
        self._started_at = monotonic()
        self._check_database = check_database

    def get_health(self) -> Health:
        database: Literal["NOT_CONFIGURED", "UP", "DOWN"] = "NOT_CONFIGURED"
        if self._check_database is not None:
            database = "UP" if self._check_database() else "DOWN"
        return Health(
            service=self._service,
            version=self._version,
            uptime_seconds=int(monotonic() - self._started_at),
            status="DOWN" if database == "DOWN" else "UP",
            database=database,
        )
