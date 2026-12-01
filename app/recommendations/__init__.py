"""Pure recommendation rules."""

from .date_window import build_date_window
from .eligibility import is_series_eligible
from .filtering import deduplicate_series, matches_explicit_preferences
from .genre_translation import translate_user_genres
from .ranking import MatchReason, RankedSeries, rank_series
from .selection import select_recommendations
from .year_range import allowed_year_range

__all__ = [
    "MatchReason",
    "RankedSeries",
    "allowed_year_range",
    "build_date_window",
    "deduplicate_series",
    "is_series_eligible",
    "matches_explicit_preferences",
    "rank_series",
    "select_recommendations",
    "translate_user_genres",
]
