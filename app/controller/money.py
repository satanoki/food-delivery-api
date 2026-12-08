import json
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel


def encode_json(value: object) -> str:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, BaseModel):
        return encode_json(value.model_dump())
    if isinstance(value, list):
        return "[" + ",".join(encode_json(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(key) + ":" + encode_json(item) for key, item in value.items()
        ) + "}"
    return json.dumps(jsonable_encoder(value), ensure_ascii=False, allow_nan=False)


class MoneyResponse(JSONResponse):
    def render(self, content: object) -> bytes:
        # Decimal amounts are JSON numbers without conversion to binary floats.
        return encode_json(content).encode("utf-8")
