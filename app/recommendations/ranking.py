"""Deterministic content affinity ranking without external providers."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.schemas import Preferences, Series

from .normalization import normalize_genres, normalize_text

STOP_WORDS = frozenset(
    {
        "a",
        "al",
        "con",
        "de",
        "del",
        "el",
        "en",
        "la",
        "las",
        "los",
        "para",
        "por",
        "que",
        "un",
        "una",
        "y",
        "and",
        "of",
        "the",
        "to",
        "with",
    }
)


@dataclass(frozen=True)
class MatchReason:
    """Structured matches that explain a ranking decision."""

    genres: tuple[str, ...]
    words: tuple[str, ...]


@dataclass(frozen=True)
class RankedSeries:
    """A series with its deterministic score and explanations."""

    series: Series
    score: tuple[int, int]
    reasons: MatchReason


def rank_series(
    candidates: Iterable[Series],
    preferences: Preferences,
    themes: tuple[str, ...] = (),
) -> list[RankedSeries]:
    """Rank eligible candidates by genres, text affinity, rating, and title."""
    requested_genres = normalize_genres(preferences.genres)
    requested_words = _content_words(preferences.description, themes)

    ranked = [
        _rank_one(
            series,
            requested_genres=requested_genres,
            requested_words=requested_words,
        )
        for series in candidates
    ]
    return sorted(
        ranked,
        key=lambda item: (
            -item.score[0],
            -item.score[1],
            item.series.rating is None,
            -(item.series.rating or 0.0),
            normalize_text(item.series.title),
            item.series.source,
            item.series.id,
        ),
    )


def _rank_one(
    series: Series,
    *,
    requested_genres: set[str],
    requested_words: set[str],
) -> RankedSeries:
    genre_matches = tuple(
        genre
        for genre in series.genres
        if normalize_genres([genre]) & requested_genres
    )
    text = normalize_text(
        f"{series.title} {series.synopsis or ''}"
    )
    series_words = set(text.split())
    word_matches = sorted(requested_words & series_words)
    reasons = MatchReason(
        genres=genre_matches,
        words=tuple(word_matches),
    )
    return RankedSeries(
        series=series,
        score=(len(genre_matches), len(word_matches)),
        reasons=reasons,
    )


def _content_words(
    description: str | None,
    themes: tuple[str, ...],
) -> set[str]:
    values = [description or "", *themes]
    normalized = normalize_text(" ".join(values))
    return {
        word
        for word in normalized.split()
        if word not in STOP_WORDS and len(word) > 1
    }
