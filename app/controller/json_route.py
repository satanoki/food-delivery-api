import json
from decimal import Decimal, InvalidOperation

from fastapi import Request
from fastapi.routing import APIRoute


def reject_nonfinite(value: str) -> Decimal:
    raise ValueError(f"{value} is outside the JSON number grammar")


class JsonRequest(Request):
    async def json(self):
        if not hasattr(self, "_json"):
            try:
                self._json = json.loads(
                    await self.body(), parse_float=Decimal, parse_constant=reject_nonfinite,
                )
            except json.JSONDecodeError:
                raise
            except (ValueError, InvalidOperation, RecursionError):
                raise json.JSONDecodeError("Invalid JSON", "", 0) from None
        return self._json


class JsonRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def route_handler(request: Request):
            return await handler(JsonRequest(request.scope, request.receive))

        return route_handler
