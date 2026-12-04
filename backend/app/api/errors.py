"""Single place mapping domain exceptions to HTTP responses."""

from typing import Final

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette import status

from app.services.exceptions import (
    AuthenticationError,
    ConflictError,
    DomainError,
    ErrorCode,
    ExternalServiceError,
    InvalidInputError,
    NotFoundError,
    PermissionDeniedError,
)

STATUS_BY_ERROR: Final[dict[type[DomainError], int]] = {
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    InvalidInputError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ExternalServiceError: status.HTTP_503_SERVICE_UNAVAILABLE,
}


class FieldError(BaseModel):
    """One field-level validation problem."""

    loc: list[str | int]
    message: str


class ErrorBody(BaseModel):
    """Consistent error body returned by every failing endpoint."""

    code: str
    message: str
    details: list[FieldError] = []


def status_for(error: DomainError) -> int:
    """Find the HTTP status of a domain error, following its class hierarchy.

    Args:
        error: Raised domain error.

    Returns:
        The HTTP status code.
    """
    for error_type in type(error).__mro__:
        if error_type in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[error_type]
    return status.HTTP_400_BAD_REQUEST


def error_body(error: DomainError) -> ErrorBody:
    """Build the common error body of a domain error.

    Args:
        error: Raised domain error.

    Returns:
        The body, also sent as the ``error`` event of streams.
    """
    details = [FieldError(loc=list(issue.loc), message=issue.message) for issue in error.details]
    return ErrorBody(code=error.code, message=error.message, details=details)


async def _handle_domain_error(_request: Request, error: Exception) -> JSONResponse:
    """Convert a domain error into a JSON error response.

    Args:
        _request: Incoming request, unused.
        error: The raised exception, always a `DomainError`.

    Returns:
        The error response.
    """
    if not isinstance(error, DomainError):
        raise error
    return JSONResponse(status_code=status_for(error), content=error_body(error).model_dump())


async def _handle_validation_error(_request: Request, error: Exception) -> JSONResponse:
    """Convert a request validation error into the common error body.

    Args:
        _request: Incoming request, unused.
        error: The raised exception, always a `RequestValidationError`.

    Returns:
        The 422 error response with field-level details.
    """
    if not isinstance(error, RequestValidationError):
        raise error
    details = [FieldError(loc=list(item["loc"]), message=item["msg"]) for item in error.errors()]
    body = ErrorBody(code=ErrorCode.VALIDATION_ERROR, message="Invalid request", details=details)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content=body.model_dump()
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Install the exception handlers on the application.

    Args:
        app: FastAPI application.
    """
    app.add_exception_handler(DomainError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
