from uuid import uuid4

from app.domain.models import UserRole


def assert_error(response, code, *, fields=(), status=400):
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert error["code"] == code
    assert error["requestId"] == response.headers["X-Request-ID"]
    if fields:
        assert {detail["field"] for detail in error["details"]} == set(fields)


def test_lab8_acceptance(live_api, accounts):
    client, use_actor = live_api
    use_actor(accounts[UserRole.ADMIN])
    restaurants = []
    for name in ("Cafe", "Bakery"):
        response = client.post("/api/v1/management/restaurants", json={
            "owner_id": str(accounts[UserRole.RESTAURANT].id), "name": name, "address": "10 Main St",
        })
        assert response.status_code == 201, response.text
        restaurants.append(response.json()["id"])
    first, second = restaurants
    menu = f"/api/v1/management/restaurants/{first}/menu-items"

    # P1–P4: multiple fields, cross-field rule, extra property, invalid JSON.
    assert_error(
        client.post(menu, json={"name": "", "price": -1, "is_available": 1}),
        "VALIDATION_ERROR", fields=("name", "price", "is_available"),
    )
    assert_error(
        client.post(menu, json={"name": "Soup", "price": 5}), "VALIDATION_ERROR",
        fields=("description",),
    )
    assert_error(client.post(menu, json={"name": "Soup", "price": 5, "role": "admin"}), "MALFORMED_JSON")
    assert_error(
        client.post(menu, content='{"name":', headers={"Content-Type": "application/json"}),
        "MALFORMED_JSON",
    )

    # P5–P6: pagination and route UUID validation on public endpoints.
    assert_error(client.get("/api/v1/restaurants?limit=1000"), "VALIDATION_ERROR", fields=("limit",))
    assert_error(
        client.get("/api/v1/restaurants/abc/menu-items"), "VALIDATION_ERROR", fields=("restaurantId",),
    )

    # P7: a valid payload still cannot order a dish from a different restaurant.
    dish = client.post(menu, json={"name": "Soup", "price": 5, "description": "Tomato"})
    assert dish.status_code == 201
    use_actor(accounts[UserRole.USER])
    assert_error(client.post("/api/v1/orders", json={
        "restaurant_id": second, "delivery_address": "20 Main St",
        "items": [{"menu_item_id": dish.json()["id"], "quantity": 1}],
    }), "INVALID_INPUT")

    # P8: valid UUID for a missing restaurant.
    assert_error(client.get(f"/api/v1/restaurants/{uuid4()}/menu-items"), "NOT_FOUND", status=404)
