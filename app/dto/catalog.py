from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, WithJsonSchema

JsonMoney = Annotated[Decimal, WithJsonSchema({"type": "number"}, mode="serialization")]


class CreateRestaurantRequest(BaseModel):
    owner_id: UUID
    name: str
    address: str
    description: str = ""
    is_active: bool = True


class UpdateRestaurantRequest(BaseModel):
    owner_id: UUID | None = None
    name: str | None = None
    description: str | None = None
    address: str | None = None
    is_active: bool | None = None


class ReplaceMenuItemRequest(BaseModel):
    name: str
    price: Decimal
    description: str | None
    is_available: bool


class CreateMenuItemRequest(ReplaceMenuItemRequest):
    description: str | None = None
    is_available: bool = True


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
