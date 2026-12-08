from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    service: str
    version: str
    uptime_seconds: int = Field(ge=0)
    status: Literal["UP"]
    database: Literal["NOT_CONFIGURED", "UP"]
