"""Contracts returned by the conversational provider."""

from typing import Literal

from pydantic import Field

from .base import ContractModel
from .preferences import Preferences

InterpretationIntent = Literal[
    "recommend",
    "refine",
    "clarify",
    "out_of_scope",
]


class InterpretationPreferences(Preferences):
    """Preferences plus transient concepts extracted by the provider."""

    themes: list[str] = Field(default_factory=list)
    similar_to: list[str] = Field(default_factory=list)


class Interpretation(ContractModel):
    """Validated interpretation of one conversational request."""

    intent: InterpretationIntent
    clarification_question: str | None = None
    preferences: Preferences
    themes: list[str] = Field(default_factory=list, max_length=5)
    similar_to: list[str] = Field(default_factory=list, max_length=5)
    ignored_exclusions: list[str] = Field(default_factory=list)


class InterpretationToolOutput(ContractModel):
    """Schema used as the forced interpretation tool input."""

    intent: InterpretationIntent
    clarification_question: str | None = None
    preferences: InterpretationPreferences


class NarrativeRecommendation(ContractModel):
    """One recommendation selected from the verified candidate set."""

    id: str
    reason: str


class Narrative(ContractModel):
    """Spanish narrative grounded in verified ranked candidates."""

    message: str
    recommendations: list[NarrativeRecommendation] = Field(
        default_factory=list
    )
