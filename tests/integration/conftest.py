import os
import socket
from threading import Event, Thread
from time import monotonic

import httpx
import pytest
import uvicorn

from app.config import Settings
from app.controller.dependencies import get_current_actor
from app.main import create_app
from app.repository.database import connect_database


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
