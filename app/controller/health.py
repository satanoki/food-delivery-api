from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.dto.health import HealthResponse, HealthUnavailableResponse
from app.controller.errors import ERROR_RESPONSES
from app.service.health import HealthService

router = APIRouter(tags=["Health"])
request_id_header = {
    "X-Request-ID": {"required": True, "schema": {"type": "string", "format": "uuid"}}
}


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


@router.get(
    "/health", response_model=HealthResponse, operation_id="getInfrastructureHealth",
    responses={
        200: {"headers": request_id_header},
        500: ERROR_RESPONSES[500],
        503: {"model": HealthUnavailableResponse, "headers": request_id_header},
    },
)
@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    operation_id="getHealth",
    responses={
        200: {"headers": request_id_header},
        500: ERROR_RESPONSES[500],
        503: {"model": HealthUnavailableResponse, "headers": request_id_header},
    },
)
def get_health(
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse | JSONResponse:
    health = service.get_health()
    if health.status == "DOWN":
        return JSONResponse(
            status_code=503,
            content=HealthUnavailableResponse.model_validate(health).model_dump(),
        )
    return HealthResponse.model_validate(health)
