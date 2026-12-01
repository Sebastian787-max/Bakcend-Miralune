"""HTTP exception handlers for user-safe errors."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import ErrorDetail, ErrorResponse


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
                "La solicitud contiene datos inválidos. "
                "Revisa los campos enviados."
            ),
        )
    )
    return JSONResponse(
        status_code=422,
        content=response.model_dump(by_alias=True),
    )
