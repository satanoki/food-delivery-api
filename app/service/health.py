from time import monotonic

from app.domain.health import Health


class HealthService:
    def __init__(self, service: str, version: str) -> None:
        self._service = service
        self._version = version
        self._started_at = monotonic()

    def get_health(self) -> Health:
        return Health(
            service=self._service,
            version=self._version,
            uptime_seconds=int(monotonic() - self._started_at),
        )
