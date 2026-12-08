from dataclasses import dataclass
from decimal import Decimal
from typing import Callable, ContextManager, Protocol, TypeVar
from uuid import UUID

from app.domain.models import (
    MenuItem, Order, OrderItem, OrderStatus, OrderStatusChange, Restaurant, User, UserRole,
)

Entity = TypeVar("Entity")


class CrudRepository(Protocol[Entity]):
    def get_by_id(self, entity_id: UUID | str) -> Entity: ...
    def list(self, limit: int, offset: int) -> list[Entity]: ...
    def update(self, entity: Entity) -> None: ...
    def delete(self, entity_id: UUID | str) -> None: ...


class UserRepository(CrudRepository[User], Protocol):
    def create(
        self, *, email: str, password_hash: str, full_name: str, role: UserRole = UserRole.USER
    ) -> User: ...

    def get_by_email(self, email: str) -> User: ...

    def get_by_id(
        self, entity_id: UUID | str, *, for_share: bool = False, for_update: bool = False,
    ) -> User: ...

    def update_role(self, user_id: UUID, role: UserRole) -> User: ...


class RestaurantRepository(CrudRepository[Restaurant], Protocol):
    def create(
        self, *, owner_id: UUID, name: str, address: str, description: str = "",
        is_active: bool = True,
    ) -> Restaurant: ...

    def get_by_id(
        self, entity_id: UUID | str, *, for_share: bool = False, for_update: bool = False,
    ) -> Restaurant: ...

    def list(
        self, limit: int, offset: int, *, active_only: bool = False, owner_id: UUID | None = None,
    ) -> list[Restaurant]: ...


class MenuItemRepository(CrudRepository[MenuItem], Protocol):
    def create(
        self, *, restaurant_id: UUID, name: str, description: str | None, price: Decimal,
        is_available: bool = True,
    ) -> MenuItem: ...

    def get_by_id(self, entity_id: UUID | str, *, for_share: bool = False) -> MenuItem: ...

    def list_by_restaurant(
        self, restaurant_id: UUID, limit: int, offset: int, *, available_only: bool = False,
    ) -> list[MenuItem]: ...


class OrderRepository(Protocol):
    def create(self, *, customer_id: UUID, restaurant_id: UUID, delivery_address: str) -> Order: ...

    def get_by_id(self, order_id: UUID | str, *, for_update: bool = False) -> Order: ...

    def list(
        self, limit: int, offset: int, *, customer_id: UUID | None = None,
        restaurant_id: UUID | None = None, courier_id: UUID | None = None,
        status: OrderStatus | None = None, owner_id: UUID | None = None,
    ) -> list[Order]: ...

    def update_status(self, order_id: UUID, status: OrderStatus) -> None: ...

    def assign_courier(self, order_id: UUID, courier_id: UUID) -> None: ...

    def has_open_orders(self, user_id: UUID, role: UserRole) -> bool: ...


class OrderItemRepository(Protocol):
    def create(
        self, *, order_id: UUID, menu_item_id: UUID, quantity: int, unit_price: Decimal,
    ) -> OrderItem: ...

    def list_by_order(self, order_id: UUID) -> list[OrderItem]: ...


class OrderStatusHistoryRepository(Protocol):
    def create(
        self, *, order_id: UUID, changed_by: UUID, old_status: OrderStatus | None,
        new_status: OrderStatus,
    ) -> OrderStatusChange: ...

    def list_by_order(self, order_id: UUID) -> list[OrderStatusChange]: ...


@dataclass(frozen=True)
class Repositories:
    users: UserRepository
    restaurants: RestaurantRepository
    menu_items: MenuItemRepository
    orders: OrderRepository
    order_items: OrderItemRepository
    order_status_history: OrderStatusHistoryRepository


RepositoryTransaction = Callable[[], ContextManager[Repositories]]
