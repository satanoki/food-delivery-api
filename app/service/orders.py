from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.domain.actor import Actor
from app.domain.errors import ErrConflict, ErrForbidden, ErrInvalidInput
from app.domain.models import Order, OrderItem, OrderStatus, OrderStatusChange, UserRole
from app.repository.interfaces import Repositories, RepositoryTransaction
from app.service.auth import lock_actor

PREVIOUS_STATUS = {
    OrderStatus.CONFIRMED: OrderStatus.PENDING,
    OrderStatus.PREPARING: OrderStatus.CONFIRMED,
    OrderStatus.READY: OrderStatus.PREPARING,
    OrderStatus.DELIVERING: OrderStatus.READY,
    OrderStatus.DELIVERED: OrderStatus.DELIVERING,
    OrderStatus.CANCELLED: OrderStatus.PENDING,
}
STATUS_ROLES = {
    OrderStatus.CONFIRMED: (UserRole.RESTAURANT,),
    OrderStatus.PREPARING: (UserRole.RESTAURANT,),
    OrderStatus.READY: (UserRole.RESTAURANT,),
    OrderStatus.DELIVERING: (UserRole.COURIER,),
    OrderStatus.DELIVERED: (UserRole.COURIER,),
    OrderStatus.CANCELLED: (UserRole.USER, UserRole.ADMIN),
}
ASSIGNABLE_STATUSES = {OrderStatus.CONFIRMED, OrderStatus.PREPARING, OrderStatus.READY}


@dataclass(frozen=True)
class RequestedItem:
    menu_item_id: UUID
    quantity: int


@dataclass(frozen=True)
class OrderLine:
    item: OrderItem

    @property
    def line_total(self) -> Decimal:
        return self.item.unit_price * self.item.quantity


@dataclass(frozen=True)
class OrderSummary:
    order: Order
    total: Decimal


@dataclass(frozen=True)
class OrderDetails:
    order: Order
    items: list[OrderLine]

    @property
    def total(self) -> Decimal:
        return sum((line.line_total for line in self.items), Decimal("0.00"))


@dataclass(frozen=True)
class DeliveryDetails:
    order: Order
    restaurant_address: str


class OrderService:
    def __init__(
        self, repos: Repositories, transaction: RepositoryTransaction,
        publish_status: Callable[[OrderStatusChange], None] | None = None,
    ) -> None:
        self.repos = repos
        self.transaction = transaction
        self.publish_status = publish_status

    def create(
        self, actor: Actor, restaurant_id: UUID, delivery_address: str, items: list[RequestedItem],
    ) -> OrderDetails:
        actor.require_role(UserRole.USER)
        if not items:
            raise ErrInvalidInput("An order must contain at least one item")
        if any(type(item.quantity) is not int or not 1 <= item.quantity <= 2147483647 for item in items):
            raise ErrInvalidInput("Quantity must be a positive 32-bit integer")
        quantities = {item.menu_item_id: item.quantity for item in items}
        if len(quantities) != len(items):
            raise ErrInvalidInput("Menu items must be unique within an order")

        with self.transaction() as repos:
            lock_actor(repos, actor)
            restaurant = repos.restaurants.get_by_id(restaurant_id, for_share=True)
            if not restaurant.is_active:
                raise ErrConflict("Restaurant is inactive")
            prices = {}
            for item_id in sorted(quantities):
                item = repos.menu_items.get_by_id(item_id, for_share=True)
                if item.restaurant_id != restaurant_id:
                    raise ErrInvalidInput("All menu items must belong to the selected restaurant")
                if not item.is_available:
                    raise ErrConflict("Menu item is unavailable")
                prices[item_id] = item.price

            order = repos.orders.create(
                customer_id=actor.id, restaurant_id=restaurant_id, delivery_address=delivery_address,
            )
            lines = [
                OrderLine(repos.order_items.create(
                    order_id=order.id, menu_item_id=item_id, quantity=quantity,
                    unit_price=prices[item_id],
                ))
                for item_id, quantity in quantities.items()
            ]
            repos.order_status_history.create(
                order_id=order.id, changed_by=actor.id, old_status=None, new_status=order.status,
            )
            return OrderDetails(order, lines)

    def list(
        self, actor: Actor, limit: int, offset: int, *, restaurant_id: UUID | None = None,
        status: OrderStatus | None = None,
    ) -> list[OrderSummary] | list[Order]:
        if restaurant_id is not None:
            restaurant = self.repos.restaurants.get_by_id(restaurant_id)
            if actor.role == UserRole.RESTAURANT and restaurant.owner_id != actor.id:
                raise ErrForbidden("This restaurant belongs to another account")

        orders = self.repos.orders.list(
            limit, offset, restaurant_id=restaurant_id, status=status,
            customer_id=actor.id if actor.role == UserRole.USER else None,
            owner_id=actor.id if actor.role == UserRole.RESTAURANT else None,
            courier_id=actor.id if actor.role == UserRole.COURIER else None,
        )
        if actor.role == UserRole.COURIER:
            return orders
        return [OrderSummary(order, self._details(self.repos, order).total) for order in orders]

    def get(self, actor: Actor, order_id: UUID) -> OrderDetails | DeliveryDetails:
        order = self.repos.orders.get_by_id(order_id)
        self._check_access(self.repos, actor, order)
        return self._view(self.repos, actor, order)

    def authorize_subscription(self, actor: Actor, order_id: UUID) -> None:
        actor.require_role(UserRole.USER)
        order = self.repos.orders.get_by_id(order_id)
        self._check_access(self.repos, actor, order)

    def change_status(
        self, actor: Actor, order_id: UUID, status: OrderStatus,
    ) -> OrderDetails | DeliveryDetails:
        with self.transaction() as repos:
            lock_actor(repos, actor)
            order = repos.orders.get_by_id(order_id, for_update=True)
            if status in STATUS_ROLES:
                actor.require_role(*STATUS_ROLES[status])
            self._check_access(repos, actor, order, changing_status=True)
            if PREVIOUS_STATUS.get(status) != order.status:
                raise ErrConflict("Order status transition is not allowed")

            repos.orders.update_status(order.id, status)
            event = repos.order_status_history.create(
                order_id=order.id, changed_by=actor.id, old_status=order.status, new_status=status,
            )
            details = self._view(repos, actor, repos.orders.get_by_id(order.id))
        if self.publish_status is not None:
            self.publish_status(event)
        return details

    def assign_courier(self, actor: Actor, order_id: UUID, courier_id: UUID) -> OrderDetails:
        actor.require_role(UserRole.ADMIN)
        with self.transaction() as repos:
            courier = lock_actor(repos, actor, courier_id)[courier_id]
            order = repos.orders.get_by_id(order_id, for_update=True)
            if courier.role != UserRole.COURIER:
                raise ErrInvalidInput("The assigned account must have the courier role")
            if order.status not in ASSIGNABLE_STATUSES:
                raise ErrConflict("A courier cannot be assigned in the current order status")
            repos.orders.assign_courier(order.id, courier_id)
            return self._details(repos, repos.orders.get_by_id(order.id))

    @staticmethod
    def _check_access(
        repos: Repositories, actor: Actor, order: Order, *, changing_status: bool = False,
    ) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.USER and order.customer_id == actor.id:
            return
        if actor.role == UserRole.RESTAURANT:
            restaurant = repos.restaurants.get_by_id(order.restaurant_id, for_share=changing_status)
            if restaurant.owner_id == actor.id:
                return
        if actor.role == UserRole.COURIER:
            if order.courier_id == actor.id:
                return
            if changing_status and order.courier_id is None:
                raise ErrConflict("A courier has not been assigned")
        raise ErrForbidden("This order is unavailable to the current account")

    @staticmethod
    def _details(repos: Repositories, order: Order) -> OrderDetails:
        items = repos.order_items.list_by_order(order.id)
        return OrderDetails(order, [OrderLine(item) for item in items])

    def _view(
        self, repos: Repositories, actor: Actor, order: Order,
    ) -> OrderDetails | DeliveryDetails:
        if actor.role == UserRole.COURIER:
            restaurant = repos.restaurants.get_by_id(order.restaurant_id)
            return DeliveryDetails(order, restaurant.address)
        return self._details(repos, order)
