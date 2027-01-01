"""Custom errors, and handlers that give every error the same shape."""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException

from app.schemas.common import ErrorBody, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Parent of our custom errors, so one handler can catch them all."""

    status_code: int
    headers: Mapping[str, str] | None = None

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class UnauthorizedError(AppError):
    """The user is not logged in, or the login details or token are wrong."""

    status_code = status.HTTP_401_UNAUTHORIZED
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    """The user is logged in, but is not allowed to do this."""

    status_code = status.HTTP_403_FORBIDDEN


class NotFoundError(AppError):
    """The requested record does not exist."""

    status_code = status.HTTP_404_NOT_FOUND


class ConflictError(AppError):
    """The record is a duplicate, or its current state does not allow the action."""

    status_code = status.HTTP_409_CONFLICT


class TooManyRequestsError(AppError):
    """The caller must wait before trying again."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS

    def __init__(self, code: str, message: str, retry_after: int) -> None:
        super().__init__(code, message)
        self.headers = {"Retry-After": str(retry_after)}


class ServiceUnavailableError(AppError):
    """Something the app needs, such as the database, is down."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


def build_error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details or []))
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


def get_field_name(error: dict[str, Any]) -> str:
    """Turn a location like ("body", "skills", 0) into "skills.0"."""
    source, *path = error["loc"]
    # For broken JSON the path is a character position, not a field.
    if not path or error["type"] == "json_invalid":
        return source
    return ".".join(str(part) for part in path)


def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    return build_error_response(error.status_code, error.code, error.message, headers=error.headers)


def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
    """Handle errors raised by the framework, such as an unknown route."""
    code = HTTPStatus(error.status_code).name
    return build_error_response(error.status_code, code, error.detail, headers=error.headers)


def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    details = []
    for item in error.errors():
        # Pydantic adds this prefix to the messages from our own validators.
        message = item["msg"].removeprefix("Value error, ")
        details.append(ErrorDetail(field=get_field_name(item), message=message))
    return build_error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT, "VALIDATION_ERROR", "Invalid input.", details
    )


def handle_data_error(request: Request, error: DataError) -> JSONResponse:
    """Handle values PostgreSQL cannot store, such as text with a null character."""
    logger.warning("Database rejected a value on %s %s", request.method, request.url.path)
    return build_error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT, "VALIDATION_ERROR", "Invalid input."
    )


def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    # The server prints the full traceback after this, so one line is enough here.
    logger.error("Unexpected error on %s %s: %r", request.method, request.url.path, error)
    return build_error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "INTERNAL_SERVER_ERROR",
        "Something went wrong. Please try again later.",
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(DataError, handle_data_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
