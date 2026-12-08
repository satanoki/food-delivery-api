from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.domain.models import OrderStatus
from app.dto.catalog import JsonMoney
from app.dto.validation import NonBlankText, RequestDTO, UuidString
from app.service.orders import DeliveryDetails, OrderDetails, OrderSummary


class CreateOrderItemRequest(RequestDTO):
    menu_item_id: UuidString
    quantity: Annotated[StrictInt, Field(ge=1, le=2147483647)]


class CreateOrderRequest(RequestDTO):
    restaurant_id: UuidString
    delivery_address: NonBlankText
    items: Annotated[list[CreateOrderItemRequest], Field(min_length=1)]


class UpdateOrderStatusRequest(RequestDTO):
    status: OrderStatus


class AssignCourierRequest(RequestDTO):
    courier_id: UuidString


class CourierOrderSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    status: OrderStatus


class CourierOrderResponse(CourierOrderSummaryResponse):
    restaurant_address: str
    delivery_address: str


class OrderItemResponse(BaseModel):
    id: UUID
    menu_item_id: UUID
    quantity: int
    unit_price: JsonMoney
    line_total: JsonMoney


class OrderSummaryResponse(CourierOrderSummaryResponse):
    customer_id: UUID
    courier_id: UUID | None
    created_at: datetime
    updated_at: datetime
    total: JsonMoney

    @classmethod
    def from_summary(cls, summary: OrderSummary) -> "OrderSummaryResponse":
        return cls(**summary.order.model_dump(exclude={"delivery_address"}), total=summary.total)


class OrderResponse(OrderSummaryResponse):
    delivery_address: str
    items: list[OrderItemResponse]

    @classmethod
    def from_details(cls, details: OrderDetails) -> "OrderResponse":
        return cls(
            **details.order.model_dump(),
            total=details.total,
            items=[
                OrderItemResponse(**line.item.model_dump(exclude={"order_id"}), line_total=line.line_total)
                for line in details.items
            ],
        )


def order_view(details: OrderDetails | DeliveryDetails) -> OrderResponse | CourierOrderResponse:
    if isinstance(details, DeliveryDetails):
        order = details.order
        return CourierOrderResponse(
            id=order.id, restaurant_id=order.restaurant_id, status=order.status,
            restaurant_address=details.restaurant_address, delivery_address=order.delivery_address,
        )
    return OrderResponse.from_details(details)
