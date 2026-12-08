import json
from decimal import Decimal
from time import time
from uuid import UUID, uuid4

import jwt
import pytest
from websockets.exceptions import ConnectionClosedError, InvalidStatus
from websockets.sync.client import connect

from app.repository.postgres import create_repositories

API = "/api/v1"
ORDERS = f"{API}/orders"
RESTAURANTS = f"{API}/management/restaurants"


@pytest.fixture
def store(auth_api):
    client, register, login = auth_api
    _, admin_body, _ = register(admin=True)
    owner, owner_body, _ = register()
    admin = login(admin_body)
    assert client.patch(
        f"{API}/users/{owner['id']}", headers=admin, json={"role": "restaurant"},
    ).status_code == 200
    owner_headers = login(owner_body)
    restaurant = client.post(RESTAURANTS, headers=admin, json={
        "owner_id": owner["id"], "name": "Bistro", "address": "1 High St",
    })
    assert restaurant.status_code == 201
    restaurant_id = restaurant.json()["id"]
    return client, admin, owner_headers, restaurant_id


@pytest.fixture
def checkout(store, auth_api):
    client, admin, owner, restaurant_id = store
    _, register, login = auth_api
    customer, credentials, _ = register()
    headers = login(credentials)
    menu = f"{RESTAURANTS}/{restaurant_id}/menu-items"
    item_body = {"name": "Soup", "description": "Fresh", "price": 3.55}
    item = client.post(menu, headers=owner, json=item_body)
    assert item.status_code == 201
    order_body = {
        "restaurant_id": restaurant_id,
        "delivery_address": "2 High St",
        "items": [{"menu_item_id": item.json()["id"], "quantity": 3}],
    }
    return client, admin, owner, customer, headers, menu, item, order_body


def create_order(client, headers, body):
    response = client.post(ORDERS, headers=headers, json=body)
    assert response.status_code == 201
    return response.json(), response.headers["Location"]


def test_checkout_and_menu_crud(checkout):
    client, _, owner, customer, headers, menu, item, body = checkout
    created, path = create_order(client, headers, body)
    assert path == f"{ORDERS}/{created['id']}"
    assert created["customer_id"] == customer["id"]
    assert created["status"] == "PENDING"
    assert Decimal(str(created["total"])) == Decimal("10.65")

    orders = client.get(ORDERS, headers=headers)
    assert orders.status_code == 200
    assert [order["id"] for order in orders.json()] == [created["id"]]
    details = client.get(path, headers=headers)
    assert details.status_code == 200
    assert details.json() == created
    assert details.json()["items"][0]["quantity"] == 3
    assert Decimal(str(details.json()["items"][0]["unit_price"])) == Decimal("3.55")

    unavailable = {"name": "Soup", "description": "Fresh", "price": 4.9, "is_available": False}
    assert client.put(item.headers["Location"], headers=owner, json=unavailable).status_code == 200
    conflict = client.post(ORDERS, headers=headers, json=body)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "CONFLICT"
    assert client.get(path, headers=headers).json() == created
    cancelled = client.patch(path, headers=headers, json={"status": "CANCELLED"})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert client.get(path, headers=headers).json()["status"] == "CANCELLED"

    unused = client.post(menu, headers=owner, json={"name": "Tea", "description": "Hot", "price": 2})
    assert unused.status_code == 201
    menu_item = unused.headers["Location"]
    assert client.get(menu_item, headers=owner).status_code == 200
    assert client.delete(menu_item, headers=owner).status_code == 204
    assert client.get(menu_item, headers=owner).status_code == 404


def websocket_url(client, path):
    return str(client.base_url).replace("http://", "ws://", 1).rstrip("/") + path + "/ws"


def test_websocket_checks_handshake_and_publishes_only_committed_status(checkout, auth_api, pool):
    client, admin, _, _, headers, _, _, body = checkout
    _, register, login = auth_api
    _, outsider, _ = register()
    order, path = create_order(client, headers, body)
    endpoint = websocket_url(client, path)
    for url, credentials, status in (
        (endpoint, {}, 401),
        (endpoint, login(outsider), 403),
        (endpoint, admin, 403),
        (websocket_url(client, f"{ORDERS}/{uuid4()}"), headers, 404),
    ):
        with pytest.raises(InvalidStatus) as denied:
            connect(url, additional_headers=credentials, open_timeout=5)
        assert denied.value.response.status_code == status
        assert denied.value.response.headers["X-Request-ID"]

    with connect(endpoint, additional_headers=headers, open_timeout=5) as socket:
        rejected = client.patch(path, headers=headers, json={"status": "PENDING"})
        assert rejected.status_code == 409
        with pytest.raises(TimeoutError):
            socket.recv(timeout=0.2)
        assert client.patch(path, headers=headers, json={"status": "CANCELLED"}).status_code == 200
        event = json.loads(socket.recv(timeout=5))
        history = create_repositories(pool).order_status_history.list_by_order(UUID(order["id"]))[-1]
        assert event == {
            "type": "order.status_changed", "order_id": order["id"], "event_id": str(history.id),
            "status": "CANCELLED", "timestamp": history.created_at.isoformat(),
        }
    assert client.get(path, headers=headers).json()["status"] == "CANCELLED"


def test_websocket_closes_when_token_expires(checkout, database_settings):
    client, _, _, customer, headers, _, _, body = checkout
    _, path = create_order(client, headers, body)
    now = int(time())
    token = jwt.encode(
        {"sub": customer["id"], "role": "user", "iat": now, "exp": now + 3},
        database_settings.jwt_secret.get_secret_value(), algorithm="HS256",
    )
    with connect(
        websocket_url(client, path), additional_headers={"Authorization": f"Bearer {token}"},
        open_timeout=5,
    ) as socket:
        with pytest.raises(ConnectionClosedError) as closed:
            socket.recv(timeout=5)
        assert closed.value.rcvd.code == 1008
