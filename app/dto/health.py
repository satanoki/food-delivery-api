from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    service: str
    version: str
    uptime_seconds: int = Field(ge=0)


class HealthResponse(HealthDetails):
    status: Literal["UP"]
    database: Literal["NOT_CONFIGURED", "UP"]


class HealthUnavailableResponse(HealthDetails):
    status: Literal["DOWN"]
    database: Literal["DOWN"]
