"""Merge the filters sent with a request with the interpreted preferences."""

from app.schemas import Preferences
from app.schemas.limits import GENRES_MAX_ITEMS

from .genre_translation import translate_user_genres
from .normalization import normalize_genres


def merge_preferences(
    requested: Preferences | None,
    interpreted: Preferences,
    available_genres: list[str],
) -> tuple[Preferences, tuple[str, ...]]:
    """Combine both sources; the interpreted message wins every conflict.

    Also returns the requested genres that match no provider genre, so the
    caller can search them as themes.
    """
    if requested is None:
        return interpreted, ()

    requested_genres, unresolved = translate_user_genres(
        requested.genres, available_genres
    )
    requested_excluded, _ = translate_user_genres(
        requested.excluded_genres, available_genres
    )

    if interpreted.genres:
        genres = list(interpreted.genres)
        unresolved = ()
    else:
        genres = _without(requested_genres, interpreted.excluded_genres)
    excluded = list(
        dict.fromkeys(
            [
                *interpreted.excluded_genres,
                *_without(requested_excluded, interpreted.genres),
            ]
        )
    )
    min_year, max_year = _merge_years(requested, interpreted)

    merged = Preferences(
        genres=genres[:GENRES_MAX_ITEMS],
        excluded_genres=excluded[:GENRES_MAX_ITEMS],
        min_year=min_year,
        max_year=max_year,
        description=interpreted.description or requested.description,
    )
    return merged, unresolved


def _without(values: tuple[str, ...], removed: list[str]) -> list[str]:
    removed_keys = normalize_genres(removed)
    return [value for value in values if not normalize_genres([value]) & removed_keys]


def _merge_years(
    requested: Preferences,
    interpreted: Preferences,
) -> tuple[int | None, int | None]:
    """Merge each bound; if they cross, drop the one taken from the request."""
    min_year = (
        interpreted.min_year
        if interpreted.min_year is not None
        else requested.min_year
    )
    max_year = (
        interpreted.max_year
        if interpreted.max_year is not None
        else requested.max_year
    )
    if min_year is not None and max_year is not None and min_year > max_year:
        if interpreted.min_year is None:
            min_year = None
        else:
            max_year = None
    return min_year, max_year
