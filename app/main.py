import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

import uvicorn
import yaml
from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.controller.auth import router as auth_router
from app.controller.catalog import router as catalog_router
from app.controller.errors import configure_errors
from app.controller.health import router as health_router
from app.controller.order_updates import OrderSubscriptions, router as order_updates_router
from app.controller.orders import router as order_router
from app.repository.database import connect_database, database_is_available
from app.repository.postgres import create_repositories, repository_transaction
from app.service.auth import AuthService
from app.service.catalog import CatalogService
from app.service.health import HealthService
from app.service.orders import OrderService

OPENAPI_PATH = Path(__file__).resolve().parent.parent / "openapi.yaml"


class WebSocketAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn includes the raw query string in WebSocket access records.
        return not (isinstance(record.msg, str) and record.msg.startswith('%s - "WebSocket %s"'))


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = await run_in_threadpool(connect_database, settings) if settings.db_host else None
        try:
            repos = create_repositories(pool) if pool is not None else None
            app.state.repositories = repos
            app.state.auth_service = None
            app.state.catalog_service = None
            app.state.order_service = None
            subscriptions = app.state.order_subscriptions = OrderSubscriptions()
            if repos is not None:
                transaction = partial(repository_transaction, pool)
                app.state.auth_service = await run_in_threadpool(
                    AuthService, repos, transaction, settings.jwt_secret.get_secret_value(),
                    settings.jwt_ttl,
                )
                app.state.catalog_service = CatalogService(repos, transaction)
                publish_status = partial(asyncio.get_running_loop().call_soon_threadsafe, subscriptions.publish)
                app.state.order_service = OrderService(repos, transaction, publish_status)
            check_database = partial(database_is_available, pool) if pool is not None else None
            app.state.health_service = HealthService(
                settings.app_name, settings.app_version, check_database
            )
            yield
        finally:
            if pool is not None:
                await run_in_threadpool(pool.close)

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    with OPENAPI_PATH.open(encoding="utf-8") as spec:
        app.openapi_schema = yaml.safe_load(spec)
    configure_errors(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(catalog_router)
    app.include_router(order_router)
    app.include_router(order_updates_router)
    return app


if __name__ == "__main__":
    settings = Settings()
    logging.getLogger("uvicorn.error").addFilter(WebSocketAccessFilter())
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.http_port, access_log=False)
