"""Pure recommendation candidate selection pipeline."""

from collections.abc import Iterable
from datetime import date

from app.schemas import Preferences, Series

from .eligibility import is_series_eligible
from .filtering import deduplicate_series, matches_explicit_preferences
from .normalization import normalize_genres
from .ranking import RankedSeries, rank_series


def select_recommendations(
    candidates: Iterable[Series],
    preferences: Preferences,
    today: date,
    exclude_future: bool,
    max_results: int,
    themes: tuple[str, ...] = (),
    *,
    diversify: bool = False,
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
    ranked = rank_series(filtered, preferences, themes)
    if diversify:
        ranked = _prioritize_unrepresented_genres(ranked)
    return ranked[:max_results]


def _prioritize_unrepresented_genres(
    ranked: list[RankedSeries],
) -> list[RankedSeries]:
    remaining = list(ranked)
    diversified: list[RankedSeries] = []
    represented_genres: set[str] = set()

    while remaining:
        next_index = next(
            (
                index
                for index, item in enumerate(remaining)
                if normalize_genres(item.series.genres) - represented_genres
            ),
            0,
        )
        item = remaining.pop(next_index)
        diversified.append(item)
        represented_genres.update(normalize_genres(item.series.genres))

    return diversified
