"""Pure recommendation candidate selection pipeline."""

from collections.abc import Iterable
from datetime import date

from app.schemas import Preferences, Series

from .eligibility import is_series_eligible
from .filtering import deduplicate_series, matches_explicit_preferences
from .ranking import RankedSeries, rank_series


def select_recommendations(
    candidates: Iterable[Series],
    preferences: Preferences,
    today: date,
    exclude_future: bool,
    max_results: int,
    themes: tuple[str, ...] = (),
) -> list[RankedSeries]:
    """Filter, deduplicate, rank, and limit recommendation candidates."""
    if max_results <= 0:
        return []

    eligible = [
        series
        for series in candidates
        if is_series_eligible(series, today, exclude_future)
    ]
    unique = deduplicate_series(eligible)
    filtered = [
        series
        for series in unique
        if matches_explicit_preferences(series, preferences)
    ]
    return rank_series(filtered, preferences, themes)[:max_results]
