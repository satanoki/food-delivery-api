import logging
from datetime import datetime, timezone
from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException

from app.domain.errors import (
    ErrAlreadyExists, ErrConflict, ErrForbidden, ErrInvalidInput, ErrNotFound, ErrUnauthorized,
)

logger = logging.getLogger(__name__)
ERRORS = {
    ErrInvalidInput: (400, "INVALID_INPUT", "The request violates a data constraint"),
    ErrUnauthorized: (401, "UNAUTHORIZED", "Authentication is required"),
    ErrForbidden: (403, "FORBIDDEN", "Access denied"),
    ErrNotFound: (404, "NOT_FOUND", "Resource not found"),
    ErrAlreadyExists: (409, "CONFLICT", "The resource already exists"),
    ErrConflict: (409, "CONFLICT", "The request conflicts with the current resource"),
}


def error_response(
    request: Request, status: int, code: str, message: str, headers: dict | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers=headers,
        content={"error": {
            "code": code,
            "message": message,
            "requestId": request.state.request_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }},
    )


def domain_error(request: Request, exc: Exception) -> JSONResponse:
    status, code, message = ERRORS[type(exc)]
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return error_response(request, status, code, str(exc) or message, headers)


def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(request, 400, "VALIDATION_ERROR", "Request validation failed")


def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    status = HTTPStatus(exc.status_code)
    if status >= 500:
        return error_response(request, status, "INTERNAL_ERROR", "Internal server error", exc.headers)
    return error_response(request, status, status.name, status.phrase, exc.headers)


def configure_errors(app: FastAPI) -> None:
    for error_type in ERRORS:
        app.add_exception_handler(error_type, domain_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(HTTPException, http_error)

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:
        request.state.request_id = str(uuid4())
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error("Request failed requestId=%s type=%s", request.state.request_id, type(exc).__name__)
            response = error_response(request, 500, "INTERNAL_ERROR", "Internal server error")
        response.headers["X-Request-ID"] = request.state.request_id
        return response
