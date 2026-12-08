from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool, WithJsonSchema, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.dto.validation import NonBlankText, RequestDTO, Text, UnitPrice, UuidString

JsonMoney = Annotated[Decimal, WithJsonSchema({"type": "number"}, mode="serialization")]


class CreateRestaurantRequest(RequestDTO):
    owner_id: UuidString
    name: NonBlankText
    address: NonBlankText
    description: Text = ""
    is_active: StrictBool = True


class UpdateRestaurantRequest(RequestDTO):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    owner_id: UuidString | None = None
    name: NonBlankText | None = None
    description: Text | None = None
    address: NonBlankText | None = None
    is_active: StrictBool | None = None

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field must not be null")
        return value

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one restaurant field")
        return self


class ReplaceMenuItemRequest(RequestDTO):
    name: NonBlankText
    price: UnitPrice
    description: NonBlankText | None
    is_available: StrictBool

    @model_validator(mode="after")
    def require_description_for_available_item(self):
        if self.is_available and self.description is None:
            raise PydanticCustomError("menu_description_required", "An available item requires a description")
        return self


class CreateMenuItemRequest(ReplaceMenuItemRequest):
    description: NonBlankText | None = None
    is_available: StrictBool = True


class CatalogRestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    address: str


class RestaurantResponse(CatalogRestaurantResponse):
    owner_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CatalogMenuItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    name: str
    description: str
    price: JsonMoney


class MenuItemResponse(CatalogMenuItemResponse):
    description: str | None
    is_available: bool
    created_at: datetime
    updated_at: datetime
