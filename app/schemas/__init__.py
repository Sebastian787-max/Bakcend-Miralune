"""Application data contracts."""

from .catalog import Genre, GenreList, SeriesList
from .conversation import (
    Interpretation,
    InterpretationToolOutput,
    Narrative,
    NarrativeRecommendation,
)
from .errors import ErrorDetail, ErrorResponse
from .messages import Message
from .preferences import Preferences
from .recommendations import (
    Recommendation,
    RecommendationRequest,
    RecommendationResponse,
)
from .series import Series
from .watch_providers import (
    WatchProvider,
    WatchProviders,
    WatchRegion,
    WatchRegionList,
)

__all__ = [
    "ErrorDetail",
    "ErrorResponse",
    "Genre",
    "GenreList",
    "Interpretation",
    "InterpretationToolOutput",
    "Message",
    "Narrative",
    "NarrativeRecommendation",
    "Preferences",
    "Recommendation",
    "RecommendationRequest",
    "RecommendationResponse",
    "Series",
    "SeriesList",
    "WatchProvider",
    "WatchProviders",
    "WatchRegion",
    "WatchRegionList",
]
