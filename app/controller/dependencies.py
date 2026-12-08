import re
from typing import Annotated

from fastapi import Depends, Query, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BeforeValidator

from app.domain.actor import Actor
from app.domain.errors import ErrUnauthorized
from app.service.auth import AuthService
from app.service.catalog import CatalogService
from app.service.orders import OrderService


bearer = HTTPBearer(scheme_name="bearerAuth", auto_error=False)


def get_auth_service(request: Request) -> AuthService:
    service = request.app.state.auth_service
    if service is None:
        raise RuntimeError("The auth service requires PostgreSQL")
    return service


def get_current_actor(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> Actor:
    if credentials is None or request.app.state.auth_service is None:
        raise ErrUnauthorized("Authentication is required")
    actor, _ = get_auth_service(request).authenticate(credentials.credentials)
    request.state.actor = actor
    return actor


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


def query_integer(value: object) -> object:
    if isinstance(value, str) and not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError("Expected an integer")
    return value


CurrentActor = Annotated[Actor, Depends(get_current_actor)]
Auth = Annotated[AuthService, Depends(get_auth_service)]
Catalog = Annotated[CatalogService, Depends(get_catalog_service)]
Orders = Annotated[OrderService, Depends(get_order_service)]
Limit = Annotated[int, Query(ge=1, le=100), BeforeValidator(query_integer)]
Offset = Annotated[int, Query(ge=0), BeforeValidator(query_integer)]
