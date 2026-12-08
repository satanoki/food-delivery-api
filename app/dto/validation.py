from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictStr, WithJsonSchema,
)


def postgres_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text must not contain NUL characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Text must be valid UTF-8") from None
    return value


def json_number(value: object) -> object:
    if type(value) not in (int, float, Decimal):
        raise ValueError("Expected a JSON number")
    return value


def nonblank_text(value: str) -> str:
    if not value.strip():
        raise ValueError("Text must contain non-whitespace characters")
    return value


def uuid_string(value: object) -> object:
    if not isinstance(value, (str, UUID)):
        raise ValueError("Expected a UUID string")
    return value


Text = Annotated[StrictStr, AfterValidator(postgres_text)]
NonBlankText = Annotated[Text, Field(min_length=1, pattern=r"\S"), AfterValidator(nonblank_text)]
UuidString = Annotated[UUID, BeforeValidator(uuid_string)]
UnitPrice = Annotated[
    Decimal, BeforeValidator(json_number),
    Field(gt=0, le=Decimal("9999999999.99"), max_digits=12, decimal_places=2, allow_inf_nan=False),
    WithJsonSchema({"type": "number", "exclusiveMinimum": 0, "maximum": 9999999999.99, "multipleOf": 0.01}),
]


class RequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
