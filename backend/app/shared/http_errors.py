"""Every error the API answers with has the same shape: `code`, stable, for programs; `detail`, for people."""

from http import HTTPStatus

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.shared.domain.errors import (
    AlreadyExists,
    BusinessRuleViolation,
    DomainError,
    EmailDeliveryFailed,
    NotFound,
    PermissionDenied,
    ResourceLocked,
    StateConflict,
    TooManyRequests,
)

_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    BusinessRuleViolation: status.HTTP_400_BAD_REQUEST,
    PermissionDenied: status.HTTP_403_FORBIDDEN,
    NotFound: status.HTTP_404_NOT_FOUND,
    AlreadyExists: status.HTTP_409_CONFLICT,
    StateConflict: status.HTTP_409_CONFLICT,
    ResourceLocked: status.HTTP_423_LOCKED,
    TooManyRequests: status.HTTP_429_TOO_MANY_REQUESTS,
    EmailDeliveryFailed: status.HTTP_502_BAD_GATEWAY,
}


class ApiError(HTTPException):
    """An HTTP error with its code, for the guards and routers. Use cases raise a `DomainError`."""

    def __init__(self, status_code: int, code: str, detail: str, headers: dict[str, str] | None = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code


async def _domain_error_handler(_: Request, error: DomainError) -> JSONResponse:
    http_status = next(
        (s for t, s in _STATUS_BY_ERROR.items() if isinstance(error, t)), status.HTTP_400_BAD_REQUEST
    )
    return JSONResponse(status_code=http_status, content={"code": error.code, "detail": error.message})


async def _http_error_handler(_: Request, error: StarletteHTTPException) -> JSONResponse:
    # Those of the framework (unknown route…) have no code of their own: the name of their status.
    code = error.code if isinstance(error, ApiError) else HTTPStatus(error.status_code).name.lower()
    return JSONResponse(
        status_code=error.status_code, content={"code": code, "detail": error.detail}, headers=error.headers
    )


async def _validation_error_handler(_: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"code": "invalid_request", "detail": jsonable_encoder(error.errors())},
    )


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
