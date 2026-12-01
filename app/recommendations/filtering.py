"""Pure deduplication and explicit preference filters."""

from collections.abc import Iterable

from app.schemas import Preferences, Series

from .normalization import normalize_genres


def deduplicate_series(candidates: Iterable[Series]) -> list[Series]:
    """Keep the first series for each provider identifier."""
    unique: list[Series] = []
    seen: set[tuple[str, str]] = set()
    for series in candidates:
        key = (series.source, series.id)
        if key not in seen:
            seen.add(key)
            unique.append(series)
    return unique


def matches_explicit_preferences(
    series: Series,
    preferences: Preferences,
) -> bool:
    """Apply only explicit genre and year filters."""
    series_genres = normalize_genres(series.genres)
    requested_genres = normalize_genres(preferences.genres)
    excluded_genres = normalize_genres(preferences.excluded_genres)

    if series_genres & excluded_genres:
        return False
    if requested_genres and not series_genres & requested_genres:
        return False

    release_year = series.first_air_date.year
    if preferences.min_year is not None and release_year < preferences.min_year:
        return False
    if preferences.max_year is not None and release_year > preferences.max_year:
        return False
    return True
