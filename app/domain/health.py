from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Health:
    service: str
    version: str
    uptime_seconds: int
    status: Literal["UP", "DOWN"] = "UP"
    database: Literal["NOT_CONFIGURED", "UP", "DOWN"] = "NOT_CONFIGURED"
