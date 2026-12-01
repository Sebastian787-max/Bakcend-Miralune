"""Recommendation request and response contracts."""

from typing import Literal

from pydantic import Field, field_validator

from .base import ContractModel
from .limits import (
    CONTEXT_MAX_MESSAGES,
    MESSAGE_MAX_LENGTH,
    MESSAGE_MIN_LENGTH,
    RECOMMENDATIONS_MAX_ITEMS,
)
from .messages import Message
from .preferences import Preferences
from .series import Series

RecommendationResponseType = Literal[
    "recommendations",
    "clarification",
    "no_results",
    "out_of_scope",
]


class Recommendation(ContractModel):
    """A verified series and its grounded explanation."""

    series: Series
    reason: str


class RecommendationRequest(ContractModel):
    """Input for a recommendation request."""

    message: str = Field(
        strict=True,
        min_length=MESSAGE_MIN_LENGTH,
        max_length=MESSAGE_MAX_LENGTH,
    )
    preferences: Preferences | None = None
    context: list[Message] | None = Field(
        default=None,
        max_length=CONTEXT_MAX_MESSAGES,
    )

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class RecommendationResponse(ContractModel):
    """One of the possible recommendation flow outcomes."""

    type: RecommendationResponseType
    message: str
    preferences: Preferences
    recommendations: list[Recommendation] = Field(
        default_factory=list,
        max_length=RECOMMENDATIONS_MAX_ITEMS,
    )
