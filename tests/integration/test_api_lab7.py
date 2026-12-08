from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.domain.actor import Actor
from app.domain.models import OrderStatus, UserRole
from app.repository.postgres import create_repositories


@pytest.fixture
def accounts(pool):
    repos = create_repositories(pool)
    actors = {}
    try:
        for role in UserRole:
            user = repos.users.create(
                email=f"http-{uuid4()}@example.test", full_name=role.value,
                password_hash="fixture-hash", role=role,
            )
            actors[role] = Actor(user.id, role)
        yield actors
    finally:
        ids = [actor.id for actor in actors.values()]
        with pool.connection() as conn:
            for table in ("order_status_history", "order_items"):
                conn.execute(
                    f"DELETE FROM {table} WHERE order_id IN (SELECT id FROM orders WHERE customer_id = ANY(%s))",
                    (ids,),
                )
            conn.execute("DELETE FROM orders WHERE customer_id = ANY(%s)", (ids,))
            conn.execute(
                "DELETE FROM menu_items WHERE restaurant_id IN "
                "(SELECT id FROM restaurants WHERE owner_id = ANY(%s))", (ids,),
            )
            conn.execute("DELETE FROM restaurants WHERE owner_id = ANY(%s)", (ids,))
            conn.execute("DELETE FROM users WHERE id = ANY(%s)", (ids,))


def create_restaurant(client, use_actor, accounts, name):
    use_actor(accounts[UserRole.ADMIN])
    response = client.post("/api/v1/management/restaurants", json={
        "name": name, "address": "10 Main St", "owner_id": str(accounts[UserRole.RESTAURANT].id),
    })
    assert response.status_code == 201, response.text
    assert client.get(response.headers["location"]).status_code == 200
    return response.json()["id"]


def test_lab7_acceptance(live_api, accounts, pool):
    client, use_actor = live_api
    unauthorized = client.get("/api/v1/orders", headers={"X-User-Role": "admin"})
    assert unauthorized.status_code == 401
    restaurant_id = create_restaurant(client, use_actor, accounts, "Cafe")
    menu = f"/api/v1/management/restaurants/{restaurant_id}/menu-items"
    use_actor(accounts[UserRole.RESTAURANT])

    # P1: create a menu item with its Location and identifier.
    dish = {"name": "Pizza", "description": "Margherita", "price": 13.25, "is_available": True}
    response = client.post(menu, json=dish)
    assert response.status_code == 201, response.text
    item_id = response.json()["id"]
    item_url = f"{menu}/{item_id}"
    assert response.headers["location"] == item_url
    assert client.get(item_url).status_code == 200
    for name in ("Salad", "Pasta"):
        extra = client.post(menu, json={**dish, "name": name})
        assert extra.status_code == 201
    disposable_url = extra.headers["location"]

    # P2: filtering precedes paging.
    page = client.get(menu, params={"limit": 2})
    next_page = client.get(menu, params={"limit": 2, "offset": 2})
    assert page.status_code == next_page.status_code == 200
    assert len(page.json()) == 2 and len(next_page.json()) == 1
    assert next_page.json()[0]["id"] not in {item["id"] for item in page.json()}

    # P3/P4: full replacement and missing resource.
    dish["price"] = 20.25
    edit = client.put(item_url, json=dish)
    assert edit.status_code == 200 and edit.json()["price"] == 20.25
    missing = client.get(f"{menu}/{uuid4()}")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"

    # P5: create the order and locate its persisted card and initial history.
    use_actor(accounts[UserRole.USER])
    order_body = {
        "restaurant_id": restaurant_id, "delivery_address": "20 Main St",
        "items": [{"menu_item_id": item_id, "quantity": 3}],
    }
    created = client.post("/api/v1/orders", json=order_body)
    assert created.status_code == 201, created.text
    order_id = created.json()["id"]
    order_url = f"/api/v1/orders/{order_id}"
    assert created.headers["location"] == order_url
    assert created.json()["status"] == "PENDING"
    assert created.json()["total"] == 60.75
    assert created.json()["items"][0]["unit_price"] == 20.25
    assert client.get(order_url).json() == created.json()

    # P6: duplicate items violate an order business rule.
    invalid = client.post("/api/v1/orders", json={**order_body, "items": order_body["items"] * 2})
    assert invalid.status_code == 400 and invalid.json()["error"]["code"] == "INVALID_INPUT"

    # P7: a used item is protected by the foreign key and can be disabled instead.
    use_actor(accounts[UserRole.RESTAURANT])
    conflict = client.delete(item_url)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "CONFLICT"
    assert client.put(item_url, json={**dish, "price": 32, "is_available": False}).status_code == 200
    catalog = client.get(f"/api/v1/restaurants/{restaurant_id}/menu-items")
    assert catalog.status_code == 200
    assert item_id not in {item["id"] for item in catalog.json()}
    use_actor(accounts[UserRole.USER])
    assert client.post("/api/v1/orders", json=order_body).status_code == 409
    assert client.get(order_url).json()["items"][0]["unit_price"] == 20.25

    # P8: concurrent cancellation permits one transition and one history row.
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(client.patch, order_url, json={"status": "CANCELLED"})
            for _ in range(2)
        ]
    assert sorted(result.result().status_code for result in futures) == [200, 409]
    assert client.patch(order_url, json={"status": "CANCELLED"}).status_code == 409
    orders = client.get("/api/v1/orders", params={"restaurant_id": restaurant_id, "status": "CANCELLED"})
    assert orders.status_code == 200 and [order["id"] for order in orders.json()] == [order_id]
    repos = create_repositories(pool)
    history = repos.order_status_history.list_by_order(UUID(order_id))
    assert [(event.old_status, event.new_status) for event in history] == [
        (None, OrderStatus.PENDING), (OrderStatus.PENDING, OrderStatus.CANCELLED),
    ]

    # P9: unused item can be deleted and the HTTP body is empty.
    use_actor(accounts[UserRole.RESTAURANT])
    deleted = client.delete(disposable_url)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(disposable_url).status_code == 404


def test_delivery_and_restaurant_management(live_api, accounts):
    client, use_actor = live_api
    restaurant_id = create_restaurant(client, use_actor, accounts, "Delivery")
    restaurant_url = f"/api/v1/management/restaurants/{restaurant_id}"
    assert client.patch(restaurant_url, json={"description": "Updated"}).json()["description"] == "Updated"
    menu = f"{restaurant_url}/menu-items"
    item = client.post(menu, json={"name": "Soup", "price": 9999999999.99, "description": "Tomato"})
    assert item.status_code == 201

    use_actor(accounts[UserRole.USER])
    order = client.post("/api/v1/orders", json={
        "restaurant_id": restaurant_id, "delivery_address": "20 Main St",
        "items": [{"menu_item_id": item.json()["id"], "quantity": 2147483647}],
    })
    assert order.status_code == 201
    assert order.json(parse_float=Decimal)["total"] == Decimal("21474836469978525163.53")
    order_url = order.headers["location"]

    use_actor(accounts[UserRole.RESTAURANT])
    for status in ("CONFIRMED", "PREPARING", "READY"):
        assert client.patch(order_url, json={"status": status}).status_code == 200

    use_actor(accounts[UserRole.COURIER])
    assert client.patch(order_url, json={"status": "DELIVERING"}).status_code == 409
    use_actor(accounts[UserRole.ADMIN])
    assigned = client.patch(order_url + "/courier", json={"courier_id": str(accounts[UserRole.COURIER].id)})
    assert assigned.status_code == 200 and assigned.json()["status"] == "READY"
    assert client.patch(restaurant_url, json={"is_active": False}).status_code == 200
    assert client.get(f"/api/v1/restaurants/{restaurant_id}/menu-items").status_code == 404

    use_actor(accounts[UserRole.COURIER])
    listing = client.get("/api/v1/orders").json()
    assert listing == [{"id": order.json()["id"], "restaurant_id": restaurant_id, "status": "READY"}]
    delivering = client.patch(order_url, json={"status": "DELIVERING"})
    assert delivering.status_code == 200
    assert delivering.json() == {
        **listing[0], "status": "DELIVERING",
        "restaurant_address": "10 Main St", "delivery_address": "20 Main St",
    }
    assert client.patch(order_url, json={"status": "DELIVERED"}).status_code == 200
