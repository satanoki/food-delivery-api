import logging
import re
import traceback
from datetime import datetime, timezone
from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import SecretStr
from starlette.exceptions import HTTPException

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
SENSITIVE_VALUES = re.compile(
    r"(?i)(\b(?:password(?:_hash)?|token|secret|authorization)\b['\"]?\s*[:=]\s*)"
    r"(\"[^\"\r\n]*\"|'[^'\r\n]*'|(?:Bearer\s+)?[^\s,;]+)"
)
BEARER = re.compile(r"(?i)\bBearer\s+\S+")
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
URL_CREDENTIALS = re.compile(r"(://[^\s:/@]+:)[^\s@]+(@)")


def error_response(
    request: Request, status: int, code: str, message: str, headers: dict | None = None,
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


def domain_error(request: Request, exc: Exception) -> JSONResponse:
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


def diagnostic_traceback(exc: Exception, secrets: tuple[SecretStr | None, ...]) -> str:
    diagnostic = "".join(traceback.TracebackException.from_exception(exc).format())
    for secret in secrets:
        if secret is not None and secret.get_secret_value():
            diagnostic = diagnostic.replace(secret.get_secret_value(), "[redacted]")
    diagnostic = SENSITIVE_VALUES.sub(r"\1[redacted]", diagnostic)
    diagnostic = BEARER.sub("Bearer [redacted]", diagnostic)
    diagnostic = JWT.sub("[redacted]", diagnostic)
    return URL_CREDENTIALS.sub(r"\1[redacted]\2", diagnostic).rstrip()


def configure_errors(app: FastAPI, *, secrets: tuple[SecretStr | None, ...] = ()) -> None:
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
            logger.error(
                "Request failed requestId=%s\n%s", request.state.request_id,
                diagnostic_traceback(exc, secrets),
            )
            response = error_response(request, 500, "INTERNAL_ERROR", "Internal server error")
        response.headers["X-Request-ID"] = request.state.request_id
        route = request.scope.get("route")
        logger.info(
            "requestId=%s method=%s route=%s status=%s",
            request.state.request_id, request.method, getattr(route, "path", "-"), response.status_code,
        )
        return response
