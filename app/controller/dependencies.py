from typing import Annotated

from fastapi import Depends, Query, Request

from app.domain.actor import Actor
from app.domain.errors import ErrUnauthorized
from app.service.catalog import CatalogService
from app.service.orders import OrderService


def get_current_actor() -> Actor:
    raise ErrUnauthorized("Authentication is required")


def get_catalog_service(request: Request) -> CatalogService:
    service = request.app.state.catalog_service
    if service is None:
        raise RuntimeError("The catalog service requires PostgreSQL")
    return service


def get_order_service(request: Request) -> OrderService:
    service = request.app.state.order_service
    if service is None:
        raise RuntimeError("The order service requires PostgreSQL")
    return service


CurrentActor = Annotated[Actor, Depends(get_current_actor)]
Catalog = Annotated[CatalogService, Depends(get_catalog_service)]
Orders = Annotated[OrderService, Depends(get_order_service)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
