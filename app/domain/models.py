from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserRole(str, Enum):
    USER = "user"
    RESTAURANT = "restaurant"
    COURIER = "courier"
    ADMIN = "admin"


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    PREPARING = "PREPARING"
    READY = "READY"
    DELIVERING = "DELIVERING"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class User(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    email: str
    password_hash: str = Field(exclude=True, repr=False)
    full_name: str
    role: UserRole
    created_at: datetime
    updated_at: datetime


class Restaurant(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    owner_id: UUID
    name: str
    description: str
    address: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class MenuItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    restaurant_id: UUID
    name: str
    description: str | None
    price: Decimal
    is_available: bool
    created_at: datetime
    updated_at: datetime


class Order(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    customer_id: UUID
    restaurant_id: UUID
    courier_id: UUID | None
    status: OrderStatus
    delivery_address: str
    created_at: datetime
    updated_at: datetime


class OrderItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    order_id: UUID
    menu_item_id: UUID
    quantity: int
    unit_price: Decimal


class OrderStatusChange(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    order_id: UUID
    changed_by: UUID
    old_status: OrderStatus | None
    new_status: OrderStatus
    created_at: datetime
