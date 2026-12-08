from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

import uvicorn
from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.controller.health import router
from app.repository.database import connect_database, database_is_available
from app.repository.postgres import create_repositories
from app.service.health import HealthService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = await run_in_threadpool(connect_database, settings) if settings.db_host else None
        try:
            app.state.repositories = create_repositories(pool) if pool is not None else None
            check_database = partial(database_is_available, pool) if pool is not None else None
            app.state.health_service = HealthService(
                settings.app_name, settings.app_version, check_database
            )
            yield
        finally:
            if pool is not None:
                await run_in_threadpool(pool.close)

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.include_router(router)
    return app


if __name__ == "__main__":
    settings = Settings()
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.http_port)
