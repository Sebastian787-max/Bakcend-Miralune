"""HTTP exception handlers for user-safe errors."""

import logging
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import (
    InvalidProviderResponse,
    ProviderError,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
    SeriesNotFound,
)
from app.schemas import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

PROVIDER_ERROR_RESPONSES: dict[type[ProviderError], tuple[int, str]] = {
    SeriesNotFound: (404, "SERIES_NOT_FOUND"),
    RateLimited: (429, "RATE_LIMITED"),
    ProviderTimeout: (504, "PROVIDER_TIMEOUT"),
    InvalidProviderResponse: (502, "INVALID_PROVIDER_RESPONSE"),
    ProviderUnavailable: (503, "PROVIDER_UNAVAILABLE"),
}


async def request_validation_exception_handler(
    request: Request,
    exception: RequestValidationError,
) -> JSONResponse:
    """Return a safe validation error without reflecting submitted values."""
    del request, exception
    response = ErrorResponse(
        error=ErrorDetail(
            code="VALIDATION_ERROR",
            message=(
                "La solicitud contiene datos inválidos. Revisa los campos enviados."
            ),
        )
    )
    return JSONResponse(
        status_code=422,
        content=response.model_dump(by_alias=True),
    )


async def provider_exception_handler(
    request: Request,
    exception: ProviderError,
) -> JSONResponse:
    """Translate provider failures into the documented safe error envelope."""
    del request
    status_code, code = PROVIDER_ERROR_RESPONSES.get(
        type(exception),
        (503, "PROVIDER_UNAVAILABLE"),
    )
    response = ErrorResponse(
        error=ErrorDetail(code=code, message=exception.user_message),
    )
    return JSONResponse(
        status_code=status_code,
        content=response.model_dump(by_alias=True),
    )


async def http_exception_handler(
    request: Request,
    exception: StarletteHTTPException,
) -> JSONResponse:
    """Keep framework HTTP failures in the API's error envelope."""
    del request
    if exception.status_code == 422:
        code = "VALIDATION_ERROR"
        detail = exception.detail
        if (
            isinstance(detail, dict)
            and detail.get("code") == "YEAR_RANGE"
            and isinstance(detail.get("minimum"), int)
            and isinstance(detail.get("maximum"), int)
        ):
            message = (
                f"El año debe estar entre {detail['minimum']} y {detail['maximum']}"
            )
        else:
            message = (
                "La solicitud contiene datos inválidos. Revisa los campos enviados."
            )
    elif exception.status_code == 404:
        code = "SERIES_NOT_FOUND"
        message = "No se encontró la serie solicitada."
    else:
        code = "INTERNAL_ERROR"
        message = "No se pudo completar la solicitud."
    response = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(
        status_code=exception.status_code,
        content=response.model_dump(by_alias=True),
    )


async def internal_error_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Answer any unexpected failure with a generic envelope.

    This is a middleware rather than an `Exception` handler because Starlette
    re-raises after such a handler, and the server would log the full traceback.
    """
    try:
        return await call_next(request)
    except Exception as error:
        logger.error("Unhandled %s", type(error).__name__)
        response = ErrorResponse(
            error=ErrorDetail(
                code="INTERNAL_ERROR",
                message="No se pudo completar la solicitud.",
            )
        )
        return JSONResponse(
            status_code=500,
            content=response.model_dump(by_alias=True),
        )
