from secrets import token_urlsafe
from time import time
from uuid import UUID, uuid4

import bcrypt
import jwt
import pytest

from app.repository.postgres import create_repositories

API = "/api/v1"
ORDERS = f"{API}/orders"
MANAGEMENT = f"{API}/management/restaurants"
REGISTER = f"{API}/auth/register"
LOGIN = f"{API}/auth/login"


def assert_error(response, status, code):
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["requestId"] == response.headers["X-Request-ID"]
    assert UUID(error["requestId"]).version == 4
    if status == 401:
        assert response.headers["WWW-Authenticate"] == "Bearer"
    return error


def test_registration_and_login(auth_api, pool):
    client, register, login = auth_api
    account, body, response = register()
    assert set(account) == {"id", "email", "full_name", "role", "created_at", "updated_at"}
    assert account["role"] == "user"
    assert response.headers["Location"] == f"{API}/users/{account['id']}"
    assert "X-Request-ID" in response.headers
    saved = create_repositories(pool).users.get_by_email(body["email"])
    assert saved.password_hash != body["password"]
    assert bcrypt.checkpw(body["password"].encode(), saved.password_hash.encode())
    headers = login({**body, "email": f" {body['email'].upper()} "})
    assert client.get(ORDERS, headers=headers).status_code == 200


def test_duplicate_registration(auth_api):
    client, register, _ = auth_api
    _, body, _ = register()
    duplicate = {**body, "email": body["email"].upper()}
    assert_error(client.post(REGISTER, json=duplicate), 409, "CONFLICT")


def test_wrong_password_and_unknown_email_return_same_error(auth_api):
    client, register, _ = auth_api
    _, body, _ = register()
    password = token_urlsafe(24)
    for email in (body["email"], f"{uuid4()}@example.test"):
        error = assert_error(
            client.post(LOGIN, json={"email": email, "password": password}), 401, "UNAUTHORIZED"
        )
        assert error["message"] == "Invalid email or password"


def test_protected_route_requires_bearer(auth_api):
    client, _, _ = auth_api
    assert_error(client.get(ORDERS), 401, "UNAUTHORIZED")
    assert_error(
        client.get(ORDERS, headers={"Authorization": "Bearer invalid.token"}), 401, "UNAUTHORIZED"
    )
    assert client.get(f"{API}/restaurants").status_code == 200


@pytest.mark.parametrize("defect", ["expired", "missing_role", "bad_signature", "bad_algorithm"])
def test_bad_jwt(auth_api, database_settings, defect):
    client, register, _ = auth_api
    account, _, _ = register()
    now = int(time())
    claims = {"sub": account["id"], "role": "user", "iat": now, "exp": now + 60}
    secret = database_settings.jwt_secret.get_secret_value()
    algorithm = "HS256"
    if defect == "expired":
        claims.update(iat=now - 60, exp=now - 1)
    elif defect == "missing_role":
        del claims["role"]
    elif defect == "bad_signature":
        secret = token_urlsafe(48)
    else:
        algorithm = "HS384"
    token = jwt.encode(claims, secret, algorithm=algorithm)
    assert_error(client.get(ORDERS, headers={"Authorization": f"Bearer {token}"}), 401, "UNAUTHORIZED")


@pytest.mark.parametrize(
    "fields,code",
    [
        ({"role": "admin"}, "MALFORMED_JSON"),
        ({"email": "invalid"}, "VALIDATION_ERROR"),
        ({"password": "short"}, "VALIDATION_ERROR"),
        ({"password": "я" * 37}, "VALIDATION_ERROR"),
    ],
)
def test_registration_rejects_bad_fields(auth_api, fields, code):
    client, _, _ = auth_api
    body = {"email": f"{uuid4()}@example.test", "full_name": "HTTP Test", "password": token_urlsafe(24)}
    assert_error(client.post(REGISTER, json={**body, **fields}), 400, code)


def create_restaurant(auth_api):
    client, register, login = auth_api
    admin, admin_body, _ = register(admin=True)
    owner, owner_body, _ = register()
    admin_headers = login(admin_body)
    owner_before = login(owner_body)
    role_path = f"{API}/users/{owner['id']}"
    restaurant_body = {"owner_id": owner["id"], "name": "Bistro", "address": "1 High St"}
    assert_error(
        client.post(MANAGEMENT, json=restaurant_body, headers=owner_before), 403, "FORBIDDEN"
    )
    assert_error(
        client.patch(role_path, json={"role": "admin"}, headers=owner_before), 403, "FORBIDDEN"
    )
    promoted = client.patch(role_path, json={"role": "restaurant"}, headers=admin_headers)
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "restaurant"
    assert_error(client.get(ORDERS, headers=owner_before), 401, "UNAUTHORIZED")
    restaurant = client.post(MANAGEMENT, json=restaurant_body, headers=admin_headers)
    assert restaurant.status_code == 201
    blocked = client.patch(role_path, json={"role": "user"}, headers=admin_headers)
    assert_error(blocked, 409, "CONFLICT")
    return restaurant.json()["id"], login(owner_body), admin_headers


def test_administrative_routes_require_admin(auth_api):
    create_restaurant(auth_api)


def test_order_and_restaurant_ownership(auth_api):
    client, register, login = auth_api
    restaurant_id, owner, admin = create_restaurant(auth_api)
    _, customer_body, _ = register()
    customer = login(customer_body)
    outsider, outsider_body, _ = register()
    outsider_headers = login(outsider_body)
    menu = f"{MANAGEMENT}/{restaurant_id}/menu-items"
    item = client.post(menu, headers=owner, json={"name": "Soup", "description": "Fresh", "price": 2})
    assert item.status_code == 201
    order = client.post(ORDERS, headers=customer, json={
        "restaurant_id": restaurant_id, "delivery_address": "2 High St",
        "items": [{"menu_item_id": item.json()["id"], "quantity": 3}],
    })
    assert order.status_code == 201
    order_path = f"{ORDERS}/{order.json()['id']}"
    for method, body in (("GET", None), ("PATCH", {"status": "CANCELLED"})):
        assert_error(
            client.request(method, order_path, headers=outsider_headers, json=body), 403, "FORBIDDEN"
        )
    assert client.get(ORDERS, headers=outsider_headers).json() == []
    assert client.get(order_path, headers=owner).status_code == 200
    blocked = client.patch(
        f"{API}/users/{order.json()['customer_id']}", headers=admin, json={"role": "courier"},
    )
    assert_error(blocked, 409, "CONFLICT")
    assert client.patch(
        f"{API}/users/{outsider['id']}", headers=admin, json={"role": "restaurant"},
    ).status_code == 200
    outsider_headers = login(outsider_body)
    assert_error(client.get(menu, headers=outsider_headers), 403, "FORBIDDEN")
    assert_error(client.get(order_path, headers=outsider_headers), 403, "FORBIDDEN")
    assert client.get(MANAGEMENT, headers=outsider_headers).json() == []


def test_courier_can_only_access_assigned_orders(auth_api):
    client, register, login = auth_api
    restaurant_id, owner, admin = create_restaurant(auth_api)
    _, customer_body, _ = register()
    customer = login(customer_body)
    courier, courier_body, _ = register()
    role_path = f"{API}/users/{courier['id']}"
    assert client.patch(role_path, json={"role": "courier"}, headers=admin).status_code == 200
    courier_headers = login(courier_body)
    menu = f"{MANAGEMENT}/{restaurant_id}/menu-items"
    item = client.post(menu, headers=owner, json={"name": "Soup", "description": "Fresh", "price": 2})
    assert item.status_code == 201
    order = client.post(ORDERS, headers=customer, json={
        "restaurant_id": restaurant_id, "delivery_address": "2 High St",
        "items": [{"menu_item_id": item.json()["id"], "quantity": 3}],
    })
    assert order.status_code == 201
    order_path = f"{ORDERS}/{order.json()['id']}"
    assert_error(client.get(order_path, headers=courier_headers), 403, "FORBIDDEN")
    assert client.get(ORDERS, headers=courier_headers).json() == []
    assert client.patch(order_path, json={"status": "CONFIRMED"}, headers=owner).status_code == 200
    assert client.patch(
        f"{order_path}/courier", json={"courier_id": courier["id"]}, headers=admin,
    ).status_code == 200
    assert client.get(order_path, headers=courier_headers).status_code == 200
    assert [entry["id"] for entry in client.get(ORDERS, headers=courier_headers).json()] == [
        order.json()["id"]
    ]
    assert_error(
        client.patch(role_path, json={"role": "user"}, headers=admin), 409, "CONFLICT"
    )
