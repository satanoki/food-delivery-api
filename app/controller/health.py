from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.dto.health import HealthResponse, HealthUnavailableResponse
from app.service.health import HealthService

router = APIRouter(tags=["Health"])
request_id_header = {
    "X-Request-ID": {"required": True, "schema": {"type": "string", "format": "uuid"}}
}


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


@router.get("/health", response_model=HealthResponse, include_in_schema=False)
@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    operation_id="getHealth",
    responses={
        200: {"headers": request_id_header},
        503: {"model": HealthUnavailableResponse, "headers": request_id_header},
    },
)
def get_health(
    response: Response,
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse | JSONResponse:
    request_id = str(uuid4())
    health = service.get_health()
    if health.status == "DOWN":
        return JSONResponse(
            status_code=503,
            content=HealthUnavailableResponse.model_validate(health).model_dump(),
            headers={"X-Request-ID": request_id},
        )
    response.headers["X-Request-ID"] = request_id
    return HealthResponse.model_validate(health)
