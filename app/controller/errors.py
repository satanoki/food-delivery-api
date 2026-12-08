import json
import logging
import traceback
from datetime import datetime, timezone
from http import HTTPStatus
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.requests import HTTPConnection

from app.domain.errors import (
    ErrAlreadyExists, ErrConflict, ErrForbidden, ErrInvalidInput, ErrNotFound, ErrUnauthorized,
)
from app.dto.errors import Error, ErrorDetail, ErrorResponse

logger = logging.getLogger("uvicorn.error")
ERRORS = {
    ErrInvalidInput: (400, "INVALID_INPUT", "The request violates a data constraint"),
    ErrUnauthorized: (401, "UNAUTHORIZED", "Authentication is required"),
    ErrForbidden: (403, "FORBIDDEN", "Access denied"),
    ErrNotFound: (404, "NOT_FOUND", "Resource not found"),
    ErrAlreadyExists: (409, "CONFLICT", "The resource already exists"),
    ErrConflict: (409, "CONFLICT", "The request conflicts with the current resource"),
}
ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Invalid request"},
    "4XX": {"model": ErrorResponse, "description": "Client error"},
    500: {"model": ErrorResponse, "description": "Internal server error"},
}
def error_response(
    request: HTTPConnection, status: int, code: str, message: str, headers: dict | None = None,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    error = Error(
        code=code, message=message, requestId=request.state.request_id,
        timestamp=datetime.now(timezone.utc), details=details,
    )
    return JSONResponse(
        status_code=status, headers=headers,
        content=ErrorResponse(error=error).model_dump(mode="json", exclude_none=True),
    )


def domain_error(request: HTTPConnection, exc: Exception) -> JSONResponse:
    status, code, message = ERRORS[type(exc)]
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return error_response(request, status, code, str(exc) or message, headers)


def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    if any(error["type"] in {"json_invalid", "extra_forbidden"} for error in errors):
        return error_response(request, 400, "MALFORMED_JSON", "Request body contains invalid JSON or fields")
    details = [
        ErrorDetail(field=validation_field(error), issue=error["msg"]) for error in errors
    ]
    return error_response(request, 400, "VALIDATION_ERROR", "Request validation failed", details=details)


def validation_field(error: dict) -> str:
    if error["type"] == "menu_description_required":
        return "description"
    source, *path = error["loc"]
    field = ""
    for part in path:
        if isinstance(part, int):
            field += f"[{part}]"
        else:
            field += f".{part}" if field else part
    return field or source


def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    status = HTTPStatus(exc.status_code)
    if status >= 500:
        return error_response(request, status, "INTERNAL_ERROR", "Internal server error", exc.headers)
    code = "INVALID_INPUT" if status == 400 else status.name
    return error_response(request, status, code, status.phrase, exc.headers)


def diagnostic_traceback(exc: Exception) -> str:
    # Exception messages and locals can contain submitted values or connection credentials.
    frames = [
        f"  {frame.filename}:{frame.lineno} in {frame.name}"
        for frame in traceback.extract_tb(exc.__traceback__)
    ]
    return "\n".join(["Traceback (most recent call last):", *frames, type(exc).__name__])


def configure_errors(app: FastAPI) -> None:
    for error_type in ERRORS:
        app.add_exception_handler(error_type, domain_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(HTTPException, http_error)

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:
        started = perf_counter()
        request.state.request_id = str(uuid4())
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "Request failed requestId=%s\n%s", request.state.request_id,
                diagnostic_traceback(exc),
            )
            response = error_response(request, 500, "INTERNAL_ERROR", "Internal server error")
        response.headers["X-Request-ID"] = request.state.request_id
        route = request.scope.get("route")
        entry = {
            "requestId": request.state.request_id,
            "method": request.method,
            "path": getattr(route, "path", "<unmatched>"),
            "status": response.status_code,
            "durationMs": round((perf_counter() - started) * 1000, 3),
        }
        actor = getattr(request.state, "actor", None)
        if actor is not None:
            entry["userId"] = str(actor.id)
        logger.info("%s", json.dumps(entry, separators=(",", ":")))
        return response
