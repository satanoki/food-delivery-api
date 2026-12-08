import json
import logging
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.config import Settings
from app.controller.dependencies import get_catalog_service, get_current_actor, get_order_service
from app.controller.errors import logger
from app.domain.actor import Actor
from app.domain.errors import ErrNotFound
from app.domain.models import UserRole
from app.main import create_app


@pytest.fixture
def api():
    app = create_app(Settings.model_construct())
    catalog, orders = Mock(), Mock()
    app.dependency_overrides[get_current_actor] = lambda: Actor(uuid4(), UserRole.ADMIN)
    app.dependency_overrides[get_catalog_service] = lambda: catalog
    app.dependency_overrides[get_order_service] = lambda: orders
    with TestClient(app) as client:
        yield client, catalog, orders


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert error["code"] == code
    assert error["requestId"] == response.headers["X-Request-ID"]
    assert UUID(error["requestId"]).version == 4
    assert error["timestamp"].endswith("Z")
    return error


def test_multiple_errors_and_wrong_scalar_types(api):
    client, catalog, _ = api
    response = client.post(f"/api/v1/management/restaurants/{uuid4()}/menu-items", json={
        "name": "", "description": 3, "price": -1, "is_available": "true",
    })
    error = assert_error(response, 400, "VALIDATION_ERROR")
    assert {detail["field"] for detail in error["details"]} == {
        "name", "price", "description", "is_available",
    }
    catalog.create_menu_item.assert_not_called()


@pytest.mark.parametrize(
    "body,code,field",
    [
        ('{"name":"Soup","price":3,"role":"admin"}', "MALFORMED_JSON", None),
        ('{"name":', "MALFORMED_JSON", None),
        ('{"name":"Soup","price":NaN}', "MALFORMED_JSON", None),
        ('{"name":"Soup","price":3}', "VALIDATION_ERROR", "description"),
        ('{"name":"Soup","price":3,"description":"  "}', "VALIDATION_ERROR", "description"),
        ('{"name":"Soup","price":9999999999.9900001}', "VALIDATION_ERROR", "price"),
        ('{"name":"Soup","price":"3.00"}', "VALIDATION_ERROR", "price"),
        ('{"name":"Soup","price":true}', "VALIDATION_ERROR", "price"),
    ],
)
def test_menu_body_rejected(api, body, code, field):
    client, catalog, _ = api
    response = client.post(
        f"/api/v1/management/restaurants/{uuid4()}/menu-items",
        headers={"Content-Type": "application/json"}, content=body,
    )
    error = assert_error(response, 400, code)
    if field is not None:
        assert error["details"][0]["field"] == field
    catalog.create_menu_item.assert_not_called()


@pytest.mark.parametrize(
    "path,field",
    [
        ("/restaurants?limit=1000", "limit"),
        ("/restaurants?limit=1.0", "limit"),
        ("/restaurants?offset=-1", "offset"),
        ("/restaurants/abc/menu-items", "restaurantId"),
        ("/orders?status=unknown", "status"),
        ("/orders?restaurant_id=abc", "restaurant_id"),
    ],
)
def test_invalid_path_and_query_parameters(api, path, field):
    client, _, _ = api
    error = assert_error(client.get(f"/api/v1{path}"), 400, "VALIDATION_ERROR")
    assert error["details"][0]["field"] == field


@pytest.mark.parametrize("body", [{}, {"name": None}])
def test_patch_requires_present_nonnull_fields(api, body):
    client, catalog, _ = api
    response = client.patch(f"/api/v1/management/restaurants/{uuid4()}", json=body)
    assert_error(response, 400, "VALIDATION_ERROR")
    catalog.update_restaurant.assert_not_called()


def test_nested_item_validation(api):
    client, _, orders = api
    body = {
        "restaurant_id": str(uuid4()), "delivery_address": "Main Street",
        "items": [{"menu_item_id": str(uuid4()), "quantity": True}],
    }
    error = assert_error(client.post("/api/v1/orders", json=body), 400, "VALIDATION_ERROR")
    assert error["details"][0]["field"] == "items[0].quantity"
    body["items"][0] |= {"quantity": 1, "price": 0.01}
    assert_error(client.post("/api/v1/orders", json=body), 400, "MALFORMED_JSON")
    orders.create.assert_not_called()


def test_404_uses_common_error_schema(api):
    client, catalog, _ = api
    catalog.list_public_menu.side_effect = ErrNotFound()
    assert_error(client.get(f"/api/v1/restaurants/{uuid4()}/menu-items"), 404, "NOT_FOUND")
    assert_error(client.get("/unknown"), 404, "NOT_FOUND")
    unsupported = client.post("/api/v1/restaurants")
    assert_error(unsupported, 405, "METHOD_NOT_ALLOWED")
    assert unsupported.headers["Allow"] == "GET"


def test_500_keeps_diagnostics_in_log_without_secrets(api, caplog):
    client, catalog, _ = api
    secret = "synthetic-secret"
    catalog.list_public_restaurants.side_effect = RuntimeError(f"database offline; password={secret}")
    logger.addHandler(caplog.handler)
    try:
        response = client.get("/api/v1/restaurants", headers={"X-Request-ID": "client-supplied"})
    finally:
        logger.removeHandler(caplog.handler)
    error = assert_error(response, 500, "INTERNAL_ERROR")
    assert set(error) == {"code", "message", "requestId", "timestamp"}
    assert error["message"] == "Internal server error"
    assert error["requestId"] in caplog.text
    assert "Traceback" in caplog.text and "RuntimeError" in caplog.text
    assert "database offline" not in response.text and "database offline" not in caplog.text
    assert secret not in caplog.text and secret not in response.text


def test_runtime_openapi_documents_validation_as_400(api):
    client, _, _ = api
    response = client.get("/openapi.json")
    assert response.headers["X-Request-ID"]
    spec = response.json()
    operations = spec["paths"]["/api/v1/orders"]
    for operation in operations.values():
        assert "400" in operation["responses"]
        assert "422" not in operation["responses"]

    documented = {
        (method.upper(), path): operation["operationId"]
        for path, methods in spec["paths"].items()
        for method, operation in methods.items() if method != "parameters"
    }
    implemented = {
        (method, route.path): route.operation_id
        for route in client.app.routes if isinstance(route, APIRoute) and route.include_in_schema
        for method in route.methods
    }
    assert documented == implemented
    for route in client.app.routes:
        if not isinstance(route, APIRoute) or not route.include_in_schema:
            continue
        protected = any(dependency.call is get_current_actor for dependency in route.dependant.dependencies)
        for method in route.methods:
            operation = spec["paths"][route.path][method.lower()]
            assert operation.get("security", spec["security"]) == (
                [{"bearerAuth": []}] if protected else []
            )
            if protected:
                assert {"401", "403"} <= operation["responses"].keys()


def test_http_access_log_has_request_details_without_submitted_values(api, caplog):
    client, catalog, _ = api
    secret = "sentinel-sensitive-value"
    catalog.list_public_restaurants.return_value = []
    caplog.set_level(logging.INFO, logger=logger.name)
    logger.addHandler(caplog.handler)
    try:
        public = client.get(f"/api/v1/restaurants?token={secret}")
        missing = client.get(f"/{secret}", headers={"Authorization": f"Bearer {secret}"})
    finally:
        logger.removeHandler(caplog.handler)

    events = {
        event["requestId"]: event
        for message in {record.getMessage() for record in caplog.records}
        if message.startswith("{")
        for event in [json.loads(message)]
    }
    for response, path, status in (
        (public, "/api/v1/restaurants", 200), (missing, "<unmatched>", 404),
    ):
        event = events[response.headers["X-Request-ID"]]
        assert event["method"] == "GET" and event["path"] == path and event["status"] == status
        assert isinstance(event["durationMs"], (int, float)) and event["durationMs"] >= 0
    assert secret not in caplog.text
