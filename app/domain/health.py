from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Health:
    service: str
    version: str
    uptime_seconds: int
    status: Literal["UP"] = "UP"
    database: Literal["NOT_CONFIGURED"] = "NOT_CONFIGURED"
