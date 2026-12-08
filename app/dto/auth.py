import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictStr

from app.domain.models import UserRole
from app.dto.validation import NonBlankText, RequestDTO, Text

LOCAL_PART = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def canonical_email(value: str) -> str:
    email = value.strip().lower()
    local, _, domain = email.rpartition("@")
    try:
        labels = domain.encode("idna").decode("ascii").split(".")
    except UnicodeError:
        raise ValueError("Expected a valid email address") from None
    if (
        len(local) > 64 or not LOCAL_PART.fullmatch(local)
        or len(labels) < 2 or not all(DOMAIN_LABEL.fullmatch(label) for label in labels)
        or len(local) + 1 + len(".".join(labels)) > 254
    ):
        raise ValueError("Expected a valid email address")
    return email


def bcrypt_password(value: str) -> str:
    try:
        byte_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Password must be valid UTF-8") from None
    if byte_length > 72:
        raise ValueError("Password must contain at most 72 UTF-8 bytes")
    return value


Email = Annotated[Text, AfterValidator(canonical_email), Field(json_schema_extra={"format": "email"})]
Password = Annotated[
    StrictStr, AfterValidator(bcrypt_password),
    Field(json_schema_extra={"format": "password", "writeOnly": True}),
]


class RegisterRequest(RequestDTO):
    email: Email
    full_name: NonBlankText
    password: Annotated[Password, Field(min_length=8)]


class LoginRequest(RequestDTO):
    email: Email
    password: Annotated[Password, Field(min_length=1)]


class UpdateUserRoleRequest(RequestDTO):
    role: UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    email: str = Field(json_schema_extra={"format": "email"})
    full_name: NonBlankText
    role: UserRole
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str = Field(min_length=1)
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int = Field(ge=1)
