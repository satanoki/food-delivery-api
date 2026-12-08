from uuid import UUID

from fastapi import APIRouter, Request

from app.controller.dependencies import CurrentActor, Limit, Offset, Orders
from app.controller.errors import ERROR_RESPONSES
from app.controller.json_route import JsonRoute
from app.controller.money import MoneyResponse
from app.domain.models import OrderStatus
from app.dto.orders import (
    AssignCourierRequest, CourierOrderResponse, CourierOrderSummaryResponse, CreateOrderRequest,
    OrderResponse, OrderSummaryResponse, UpdateOrderStatusRequest, order_view,
)
from app.service.orders import OrderSummary, RequestedItem

router = APIRouter(
    prefix="/api/v1/orders", tags=["Orders"], route_class=JsonRoute, responses=ERROR_RESPONSES,
)


@router.get(
    "", response_model=list[OrderSummaryResponse | CourierOrderSummaryResponse], operation_id="listOrders",
)
def list_orders(
    actor: CurrentActor, service: Orders, limit: Limit = 20, offset: Offset = 0,
    restaurant_id: UUID | None = None, status: OrderStatus | None = None,
):
    orders = service.list(actor, limit, offset, restaurant_id=restaurant_id, status=status)
    return MoneyResponse([
        OrderSummaryResponse.from_summary(order)
        if isinstance(order, OrderSummary) else CourierOrderSummaryResponse.model_validate(order)
        for order in orders
    ])


@router.post("", status_code=201, response_model=OrderResponse, operation_id="createOrder")
def create_order(body: CreateOrderRequest, actor: CurrentActor, service: Orders, request: Request):
    details = service.create(
        actor, body.restaurant_id, body.delivery_address,
        [RequestedItem(item.menu_item_id, item.quantity) for item in body.items],
    )
    location = request.url_for("get_order", orderId=details.order.id).path
    return MoneyResponse(OrderResponse.from_details(details), 201, {"Location": location})


@router.get("/{orderId}", response_model=OrderResponse | CourierOrderResponse, operation_id="getOrder")
def get_order(orderId: UUID, actor: CurrentActor, service: Orders):
    return MoneyResponse(order_view(service.get(actor, orderId)))


@router.patch(
    "/{orderId}", response_model=OrderResponse | CourierOrderResponse, operation_id="updateOrderStatus",
)
def change_status(orderId: UUID, body: UpdateOrderStatusRequest, actor: CurrentActor, service: Orders):
    return MoneyResponse(order_view(service.change_status(actor, orderId, body.status)))


@router.patch("/{orderId}/courier", response_model=OrderResponse, operation_id="assignOrderCourier")
def assign_courier(orderId: UUID, body: AssignCourierRequest, actor: CurrentActor, service: Orders):
    return MoneyResponse(OrderResponse.from_details(service.assign_courier(actor, orderId, body.courier_id)))
