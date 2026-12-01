"""Ports implemented by external provider adapters."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.schemas import Series


@dataclass(frozen=True)
class DiscoverCriteria:
    """Filters supplied to a series provider."""

    genres: tuple[str, ...] = ()
    excluded_genres: tuple[str, ...] = ()
    themes: tuple[str, ...] = ()
    date_from: date | None = None
    date_to: date | None = None
    page: int = 1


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

    async def search_title(self, title: str) -> list[Series]: ...

    async def get_detail(self, series_id: str) -> Series | None: ...

    async def list_genres(self) -> list[str]: ...
