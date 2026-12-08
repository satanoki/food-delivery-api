import os
import socket
from secrets import token_urlsafe
from threading import Event, Thread
from time import monotonic
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn

from app.config import Settings
from app.controller.dependencies import get_current_actor
from app.domain.actor import Actor
from app.domain.models import UserRole
from app.main import create_app
from app.repository.database import connect_database
from app.repository.postgres import create_repositories


@pytest.fixture(scope="session")
def database_settings():
    test_database = os.getenv("TEST_DB_NAME")
    if not test_database:
        pytest.skip("Set TEST_DB_NAME to a separate migrated PostgreSQL database")

    settings = Settings()
    if test_database == settings.db_name:
        pytest.fail("TEST_DB_NAME must differ from DB_NAME")
    if not settings.db_host:
        pytest.fail("PostgreSQL connection settings are required")
    return settings.model_copy(update={
        "db_host": "127.0.0.1",
        "db_port": settings.db_host_port,
        "db_name": test_database,
    })


@pytest.fixture(scope="session")
def pool(database_settings):
    database_pool = connect_database(database_settings)
    try:
        yield database_pool
    finally:
        database_pool.close()


@pytest.fixture
def account_ids(pool):
    ids = []
    try:
        yield ids
    finally:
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


@pytest.fixture
def accounts(pool, account_ids):
    repos = create_repositories(pool)
    actors = {}
    for role in UserRole:
        user = repos.users.create(
            email=f"http-{uuid4()}@example.test", full_name=role.value,
            password_hash="fixture-hash", role=role,
        )
        account_ids.append(user.id)
        actors[role] = Actor(user.id, role)
    return actors


@pytest.fixture
def live_api(database_settings):
    app = create_app(database_settings)

    def use_actor(actor):
        app.dependency_overrides[get_current_actor] = lambda: actor

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 10
            while not server.started and thread.is_alive() and monotonic() < deadline:
                Event().wait(0.01)
            assert server.started, "The loopback HTTP server did not start"
            port = listener.getsockname()[1]
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                yield client, use_actor
        finally:
            server.should_exit = True
            thread.join(timeout=10)


@pytest.fixture
def auth_api(live_api, pool, account_ids):
    client, _ = live_api

    def register(*, admin=False):
        body = {
            "email": f"http-{uuid4()}@example.test",
            "full_name": "HTTP Test",
            "password": token_urlsafe(24),
        }
        response = client.post("/api/v1/auth/register", json=body)
        assert response.status_code == 201
        account = response.json()
        account_ids.append(UUID(account["id"]))
        if admin:
            create_repositories(pool).users.update_role(account["id"], UserRole.ADMIN)
        return account, body, response

    def login(body):
        response = client.post("/api/v1/auth/login", json={
            "email": body["email"], "password": body["password"],
        })
        assert response.status_code == 200
        assert response.json()["token_type"] == "Bearer"
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return client, register, login
