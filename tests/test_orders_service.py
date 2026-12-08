from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.domain.actor import Actor
from app.domain.errors import ErrConflict, ErrForbidden, ErrInvalidInput
from app.domain.models import Order, OrderItem, OrderStatus, UserRole
from app.repository.interfaces import Repositories
from app.service.orders import OrderService, RequestedItem


@pytest.fixture
def scenario():
    repos = Mock(spec=Repositories)
    repos.users = Mock()
    repos.restaurants = Mock()
    repos.menu_items = Mock()
    repos.orders = Mock()
    repos.order_items = Mock()
    repos.order_status_history = Mock()
    service = OrderService(repos, lambda: nullcontext(repos))
    actor = Actor(uuid4(), UserRole.USER)
    now = datetime.now(timezone.utc)
    order = Order(
        id=uuid4(), customer_id=actor.id, restaurant_id=uuid4(), courier_id=None,
        status=OrderStatus.PENDING, delivery_address="1 Main St", created_at=now, updated_at=now,
    )
    return service, repos, actor, order


def test_order_uses_historical_price_and_initial_history(scenario):
    service, repos, actor, order = scenario
    repos.users.get_by_id.return_value = Mock(role=actor.role)
    item_id = uuid4()
    repos.restaurants.get_by_id.return_value = Mock(is_active=True)
    repos.menu_items.get_by_id.return_value = Mock(
        restaurant_id=order.restaurant_id, is_available=True, price=Decimal("3.55"),
    )
    repos.orders.create.return_value = order
    repos.order_items.create.side_effect = lambda **fields: OrderItem(id=uuid4(), **fields)

    details = service.create(actor, order.restaurant_id, order.delivery_address, [RequestedItem(item_id, 3)])

    assert details.total == Decimal("10.65")
    assert details.items[0].item.unit_price == Decimal("3.55")
    repos.restaurants.get_by_id.assert_called_once_with(order.restaurant_id, for_share=True)
    repos.menu_items.get_by_id.assert_called_once_with(item_id, for_share=True)
    repos.order_status_history.create.assert_called_once_with(
        order_id=order.id, changed_by=actor.id, old_status=None, new_status=OrderStatus.PENDING,
    )


@pytest.mark.parametrize("quantity, duplicate", [(0, False), (1, True)])
def test_order_rejects_invalid_items_before_writing(scenario, quantity, duplicate):
    service, repos, actor, order = scenario
    items = [RequestedItem(uuid4(), quantity)]
    if duplicate:
        items *= 2
    with pytest.raises(ErrInvalidInput):
        service.create(actor, order.restaurant_id, order.delivery_address, items)
    repos.orders.create.assert_not_called()
    repos.order_status_history.create.assert_not_called()


@pytest.mark.parametrize(
    "role,before,after",
    [
        (UserRole.USER, "PENDING", "CANCELLED"),
        (UserRole.ADMIN, "PENDING", "CANCELLED"),
        (UserRole.RESTAURANT, "PENDING", "CONFIRMED"),
        (UserRole.RESTAURANT, "CONFIRMED", "PREPARING"),
        (UserRole.RESTAURANT, "PREPARING", "READY"),
        (UserRole.COURIER, "READY", "DELIVERING"),
        (UserRole.COURIER, "DELIVERING", "DELIVERED"),
    ],
)
def test_status_transition_records_history_and_rejects_repeat(scenario, role, before, after):
    service, repos, customer, order = scenario
    actor = Actor(customer.id if role == UserRole.USER else uuid4(), role)
    repos.users.get_by_id.return_value = Mock(role=actor.role)
    before, after = OrderStatus(before), OrderStatus(after)
    order = order.model_copy(update={
        "status": before, "courier_id": actor.id if role == UserRole.COURIER else None,
    })
    updated = order.model_copy(update={"status": after})
    repos.orders.get_by_id.side_effect = [order, updated, updated]
    repos.restaurants.get_by_id.return_value = Mock(owner_id=actor.id, address="2 Main St")
    repos.order_items.list_by_order.return_value = []

    assert service.change_status(actor, order.id, after).order.status == after
    repos.orders.get_by_id.assert_any_call(order.id, for_update=True)
    repos.orders.update_status.assert_called_once_with(order.id, after)
    repos.order_status_history.create.assert_called_once_with(
        order_id=order.id, changed_by=actor.id, old_status=before, new_status=after,
    )
    with pytest.raises(ErrConflict):
        service.change_status(actor, order.id, after)
    assert repos.orders.update_status.call_count == repos.order_status_history.create.call_count == 1


def test_status_rejects_foreign_order_and_assignment_before_confirmation(scenario):
    service, repos, _, order = scenario
    repos.orders.get_by_id.return_value = order
    customer = Actor(uuid4(), UserRole.USER)
    admin = Actor(uuid4(), UserRole.ADMIN)
    roles = {customer.id: customer.role, admin.id: admin.role}
    repos.users.get_by_id.side_effect = lambda account_id, **_: Mock(
        role=roles.get(account_id, UserRole.COURIER),
    )

    with pytest.raises(ErrForbidden):
        service.change_status(customer, order.id, OrderStatus.CANCELLED)
    with pytest.raises(ErrConflict):
        service.assign_courier(admin, order.id, uuid4())

    repos.orders.update_status.assert_not_called()
    repos.orders.assign_courier.assert_not_called()


def test_status_is_not_published_if_commit_fails(scenario):
    _, repos, actor, order = scenario
    publish = Mock()
    repos.users.get_by_id.return_value = Mock(role=actor.role)
    repos.orders.get_by_id.side_effect = [
        order, order.model_copy(update={"status": OrderStatus.CANCELLED}),
    ]
    repos.order_items.list_by_order.return_value = []

    @contextmanager
    def failing_transaction():
        yield repos
        raise ErrConflict("Commit failed")

    service = OrderService(repos, failing_transaction, publish)
    with pytest.raises(ErrConflict, match="Commit failed"):
        service.change_status(actor, order.id, OrderStatus.CANCELLED)
    repos.order_status_history.create.assert_called_once()
    publish.assert_not_called()
