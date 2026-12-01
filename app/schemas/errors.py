"""API error response contracts."""

from .base import ContractModel


class ErrorDetail(ContractModel):
    """A user-safe error code and message."""

    code: str
    message: str


class ErrorResponse(ContractModel):
    """Standard envelope for API errors."""

    error: ErrorDetail
