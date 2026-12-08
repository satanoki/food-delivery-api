import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from time import time
from uuid import UUID, uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.security.utils import get_authorization_scheme_param
from starlette.concurrency import run_in_threadpool

from app.controller.errors import diagnostic_traceback, domain_error, error_response, logger
from app.domain.errors import ErrForbidden, ErrInvalidInput, ErrNotFound, ErrUnauthorized
from app.domain.models import OrderStatusChange

router = APIRouter()
DENIALS = (ErrUnauthorized, ErrForbidden, ErrNotFound, ErrInvalidInput)
POLICY_ERRORS = (*DENIALS, asyncio.TimeoutError)


class OrderSubscriptions:
    def __init__(self) -> None:
        self.queues: dict[UUID, set[asyncio.Queue[OrderStatusChange]]] = {}

    @contextmanager
    def subscribe(self, order_id: UUID) -> Iterator[asyncio.Queue[OrderStatusChange]]:
        queue: asyncio.Queue[OrderStatusChange] = asyncio.Queue(maxsize=32)
        subscribers = self.queues.setdefault(order_id, set())
        subscribers.add(queue)
        try:
            yield queue
        finally:
            subscribers.remove(queue)
            if not subscribers:
                del self.queues[order_id]

    def publish(self, event: OrderStatusChange) -> None:
        for queue in self.queues.get(event.order_id, ()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(event)


async def wait_disconnect(socket: WebSocket) -> None:
    while (await socket.receive())["type"] != "websocket.disconnect":
        pass


@router.websocket("/api/v1/orders/{orderId}/ws")
async def order_updates(socket: WebSocket, orderId: str) -> None:
    socket.state.request_id = str(uuid4())
    auth = socket.app.state.auth_service
    orders = socket.app.state.order_service
    scheme, token = get_authorization_scheme_param(socket.headers.get("authorization"))

    def authorize() -> tuple[UUID, int]:
        if scheme.lower() != "bearer" or not token or auth is None:
            raise ErrUnauthorized("Authentication is required")
        actor, expires = auth.authenticate(token)
        try:
            order_id = UUID(orderId)
        except ValueError:
            raise ErrInvalidInput("Expected a valid order ID") from None
        orders.authorize_subscription(actor, order_id)
        return order_id, expires

    try:
        order_id, expires = await run_in_threadpool(authorize)
    except DENIALS as exc:
        response = domain_error(socket, exc)
    except Exception as exc:
        logger.error("WebSocket request failed requestId=%s\n%s", socket.state.request_id, diagnostic_traceback(exc))
        response = error_response(socket, 500, "INTERNAL_ERROR", "Internal server error")
    else:
        with socket.app.state.order_subscriptions.subscribe(order_id) as queue:
            await socket.accept(headers=[(b"x-request-id", socket.state.request_id.encode("ascii"))])
            await send_updates(socket, queue, authorize, expires)
        return
    response.headers["X-Request-ID"] = socket.state.request_id
    await socket.send_denial_response(response)


async def send_updates(
    socket: WebSocket, queue: asyncio.Queue[OrderStatusChange],
    authorize: Callable[[], tuple[UUID, int]], expires: int,
) -> None:
    disconnect = asyncio.create_task(wait_disconnect(socket))
    try:
        while True:
            next_event = asyncio.create_task(queue.get())
            try:
                done, _ = await asyncio.wait(
                    (disconnect, next_event), timeout=max(0, expires - time()),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if disconnect in done:
                    return
                if not done:
                    await socket.close(code=1008)
                    return
                await run_in_threadpool(authorize)
                event = next_event.result()
                await asyncio.wait_for(socket.send_json({
                    "type": "order.status_changed",
                    "order_id": str(event.order_id),
                    "event_id": str(event.id),
                    "status": event.new_status.value,
                    "timestamp": event.created_at.isoformat(),
                }), timeout=max(0, min(5, expires - time())))
            finally:
                if not next_event.done():
                    next_event.cancel()
                    await asyncio.gather(next_event, return_exceptions=True)
    except WebSocketDisconnect:
        return
    except POLICY_ERRORS:
        await socket.close(code=1008)
    except Exception as exc:
        logger.error("WebSocket delivery failed requestId=%s\n%s", socket.state.request_id, diagnostic_traceback(exc))
        await socket.close(code=1011)
    finally:
        disconnect.cancel()
        await asyncio.gather(disconnect, return_exceptions=True)
