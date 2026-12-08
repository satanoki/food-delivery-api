from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    field: str
    issue: str


class Error(BaseModel):
    code: str
    message: str
    requestId: UUID
    timestamp: datetime
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    error: Error
