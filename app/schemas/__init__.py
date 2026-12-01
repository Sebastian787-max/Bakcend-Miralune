"""Application data contracts."""

from .errors import ErrorDetail, ErrorResponse
from .messages import Message
from .preferences import Preferences
from .recommendations import (
    Recommendation,
    RecommendationRequest,
    RecommendationResponse,
)
from .series import Series

__all__ = [
    "ErrorDetail",
    "ErrorResponse",
    "Message",
    "Preferences",
    "Recommendation",
    "RecommendationRequest",
    "RecommendationResponse",
    "Series",
]
