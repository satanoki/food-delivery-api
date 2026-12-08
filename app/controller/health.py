from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response

from app.dto.health import HealthResponse
from app.service.health import HealthService

router = APIRouter(tags=["Health"])


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


@router.get("/health", response_model=HealthResponse, include_in_schema=False)
@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    operation_id="getHealth",
    responses={
        200: {
            "headers": {
                "X-Request-ID": {
                    "required": True,
                    "schema": {"type": "string", "format": "uuid"},
                }
            }
        }
    },
)
def get_health(
    response: Response,
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse:
    response.headers["X-Request-ID"] = str(uuid4())
    return HealthResponse.model_validate(service.get_health())
