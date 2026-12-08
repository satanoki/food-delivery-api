from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.domain.models import OrderStatus
from app.dto.catalog import JsonMoney
from app.service.orders import DeliveryDetails, OrderDetails, OrderSummary


class CreateOrderItemRequest(BaseModel):
    menu_item_id: UUID
    quantity: int


class CreateOrderRequest(BaseModel):
    restaurant_id: UUID
    delivery_address: str
    items: list[CreateOrderItemRequest]


class UpdateOrderStatusRequest(BaseModel):
    status: OrderStatus


class AssignCourierRequest(BaseModel):
    courier_id: UUID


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
