from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.config import Settings
from app.controller.health import router
from app.service.health import HealthService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.health_service = HealthService(settings.app_name, settings.app_version)
        yield

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.include_router(router)
    return app


if __name__ == "__main__":
    settings = Settings()
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.http_port)
