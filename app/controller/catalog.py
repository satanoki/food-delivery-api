from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.controller.dependencies import Catalog, CurrentActor, Limit, Offset
from app.controller.errors import ERROR_RESPONSES
from app.controller.json_route import JsonRoute
from app.controller.money import MoneyResponse
from app.dto.catalog import (
    CatalogMenuItemResponse, CatalogRestaurantResponse, CreateMenuItemRequest,
    CreateRestaurantRequest, MenuItemResponse, ReplaceMenuItemRequest, RestaurantResponse,
    UpdateRestaurantRequest,
)

router = APIRouter(
    prefix="/api/v1", tags=["Restaurants"], route_class=JsonRoute, responses=ERROR_RESPONSES,
)
MANAGEMENT = "/management/restaurants"
RESTAURANT = MANAGEMENT + "/{restaurantId}"
MENU = RESTAURANT + "/menu-items"
MENU_ITEM = MENU + "/{menuItemId}"


@router.get("/restaurants", response_model=list[CatalogRestaurantResponse], operation_id="listCatalogRestaurants")
def list_catalog_restaurants(service: Catalog, limit: Limit = 20, offset: Offset = 0):
    return service.list_public_restaurants(limit, offset)


@router.get(
    "/restaurants/{restaurantId}/menu-items", response_model=list[CatalogMenuItemResponse],
    operation_id="listCatalogMenuItems",
)
def list_catalog_menu(restaurantId: UUID, service: Catalog, limit: Limit = 20, offset: Offset = 0):
    items = service.list_public_menu(restaurantId, limit, offset)
    return MoneyResponse([CatalogMenuItemResponse.model_validate(item) for item in items])


@router.get(MANAGEMENT, response_model=list[RestaurantResponse], operation_id="listManagedRestaurants")
def list_managed_restaurants(
    actor: CurrentActor, service: Catalog, limit: Limit = 20, offset: Offset = 0,
):
    return service.list_restaurants(actor, limit, offset)


@router.post(MANAGEMENT, status_code=201, response_model=RestaurantResponse, operation_id="createRestaurant")
def create_restaurant(
    body: CreateRestaurantRequest, actor: CurrentActor, service: Catalog,
    request: Request, response: Response,
):
    restaurant = service.create_restaurant(actor, **body.model_dump())
    response.headers["Location"] = request.url_for(
        "get_managed_restaurant", restaurantId=restaurant.id
    ).path
    return restaurant


@router.get(RESTAURANT, response_model=RestaurantResponse, operation_id="getManagedRestaurant")
def get_managed_restaurant(restaurantId: UUID, actor: CurrentActor, service: Catalog):
    return service.get_restaurant(actor, restaurantId)


@router.patch(RESTAURANT, response_model=RestaurantResponse, operation_id="updateRestaurant")
def update_restaurant(
    restaurantId: UUID, body: UpdateRestaurantRequest, actor: CurrentActor, service: Catalog,
):
    return service.update_restaurant(actor, restaurantId, **body.model_dump(exclude_unset=True))


@router.get(MENU, response_model=list[MenuItemResponse], operation_id="listManagedMenuItems")
def list_managed_menu(
    restaurantId: UUID, actor: CurrentActor, service: Catalog,
    limit: Limit = 20, offset: Offset = 0,
):
    items = service.list_menu(actor, restaurantId, limit, offset)
    return MoneyResponse([MenuItemResponse.model_validate(item) for item in items])


@router.post(MENU, status_code=201, response_model=MenuItemResponse, operation_id="createMenuItem")
def create_menu_item(
    restaurantId: UUID, body: CreateMenuItemRequest, actor: CurrentActor,
    service: Catalog, request: Request,
):
    item = service.create_menu_item(actor, restaurantId, **body.model_dump())
    location = request.url_for(
        "get_menu_item", restaurantId=restaurantId, menuItemId=item.id,
    ).path
    return MoneyResponse(MenuItemResponse.model_validate(item), 201, {"Location": location})


@router.get(MENU_ITEM, response_model=MenuItemResponse, operation_id="getMenuItem")
def get_menu_item(restaurantId: UUID, menuItemId: UUID, actor: CurrentActor, service: Catalog):
    item = service.get_menu_item(actor, restaurantId, menuItemId)
    return MoneyResponse(MenuItemResponse.model_validate(item))


@router.put(MENU_ITEM, response_model=MenuItemResponse, operation_id="replaceMenuItem")
def replace_menu_item(
    restaurantId: UUID, menuItemId: UUID, body: ReplaceMenuItemRequest,
    actor: CurrentActor, service: Catalog,
):
    item = service.replace_menu_item(actor, restaurantId, menuItemId, **body.model_dump())
    return MoneyResponse(MenuItemResponse.model_validate(item))


@router.delete(MENU_ITEM, status_code=204, operation_id="deleteMenuItem")
def delete_menu_item(restaurantId: UUID, menuItemId: UUID, actor: CurrentActor, service: Catalog):
    service.delete_menu_item(actor, restaurantId, menuItemId)
    return Response(status_code=204)
