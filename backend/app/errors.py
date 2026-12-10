"""One error format for the whole API:

    {"error": {"code": "not_found", "message": "Repository not found", "details": {}}}

The frontend can always read error.code to decide what to show, whatever went wrong.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for errors we raise on purpose. Subclasses fix the status and code."""

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message, {"retry_after": retry_after})


class UpstreamError(AppError):
    """GitHub or Gemini failed or is unreachable."""

    status_code = 502
    code = "upstream_unavailable"


class ServiceUnavailableError(AppError):
    """Our own dependency (the database) is down."""

    status_code = 503
    code = "service_unavailable"


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


async def handle_app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    headers = {}
    if isinstance(exc, RateLimitedError):
        headers["Retry-After"] = str(exc.details["retry_after"])
    return JSONResponse(
        error_body(exc.code, exc.message, exc.details), exc.status_code, headers=headers
    )


async def handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields = [{"location": list(err["loc"]), "message": err["msg"]} for err in exc.errors()]
    return JSONResponse(
        error_body("validation_error", "The request is invalid", {"fields": fields}), 422
    )


async def handle_http_exception(_: Request, exc: Exception) -> JSONResponse:
    # Raised by FastAPI itself, e.g. 404 for an unknown URL or 405 for a wrong method.
    assert isinstance(exc, StarletteHTTPException)
    codes = {404: "not_found", 405: "method_not_allowed"}
    return JSONResponse(
        error_body(codes.get(exc.status_code, "http_error"), str(exc.detail)), exc.status_code
    )


async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    # Log the real error for us; never send stack traces or internals to the browser.
    logger.exception("Unhandled error", exc_info=exc)
    return JSONResponse(error_body("internal_error", "Something went wrong"), 500)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)
