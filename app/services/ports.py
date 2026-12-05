"""Ports implemented by external provider adapters."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.recommendations.ranking import RankedSeries
from app.schemas import (
    Genre,
    Interpretation,
    Message,
    Narrative,
    Preferences,
    Series,
    WatchProviders,
    WatchRegion,
)


@dataclass(frozen=True)
class DiscoverCriteria:
    """Filters supplied to a series provider."""

    genres: tuple[str, ...] = ()
    excluded_genres: tuple[str, ...] = ()
    themes: tuple[str, ...] = ()
    date_from: date | None = None
    date_to: date | None = None
    page: int = 1
    match_any_genre: bool = False


@dataclass(frozen=True)
class KeywordMatch:
    """Resolved TMDB keyword for a requested theme."""

    theme: str
    keyword_id: int
    keyword_name: str
    exact: bool


@dataclass(frozen=True)
class DiscoverResult:
    """Series and keyword-resolution diagnostics from discovery."""

    series: list[Series]
    keyword_matches: list[KeywordMatch]
    unresolved_themes: list[str]


class SeriesProvider(Protocol):
    """Async operations for obtaining verified series metadata."""

    async def discover(self, criteria: DiscoverCriteria) -> DiscoverResult: ...

    async def search_title(
        self,
        title: str,
        year: int | None = None,
    ) -> list[Series]: ...

    async def get_detail(self, series_id: str) -> Series | None: ...

    async def get_watch_providers(
        self,
        series_id: str,
        region: str,
    ) -> WatchProviders: ...

    async def list_watch_regions(self) -> list[WatchRegion]: ...

    async def list_genres(self) -> list[str]: ...

    async def list_genre_options(self) -> list[Genre]: ...


class ConversationalProvider(Protocol):
    """Async natural-language interpretation and grounding."""

    async def interpret(
        self,
        message: str,
        context: list[Message],
        previous_preferences: Preferences | None,
        allowed_genres: list[str],
        min_year: int,
        max_year: int,
    ) -> Interpretation: ...

    async def write(
        self,
        preferences: Preferences,
        ranked_candidates: list[RankedSeries],
        max_results: int,
        *,
        unapplied_exclusions: tuple[str, ...] = (),
        references: tuple[Series, ...] = (),
    ) -> Narrative: ...
