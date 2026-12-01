"""Catalog and series-detail endpoints used by the frontend."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.clock import Clock, get_clock
from app.core.errors import SeriesNotFound
from app.core.settings import Settings
from app.recommendations.date_window import build_date_window
from app.recommendations.eligibility import is_series_eligible
from app.recommendations.filtering import deduplicate_series
from app.schemas import GenreList, Series, SeriesList
from app.services.dependencies import get_app_settings, get_series_provider
from app.services.ports import DiscoverCriteria, SeriesProvider

router = APIRouter(prefix="/api")
MAX_CATALOG_RESULTS = 20
MIN_SEARCH_LENGTH = 1
MAX_SEARCH_LENGTH = 100


@router.get("/genres", response_model=GenreList)
async def list_genres(
    series_provider: SeriesProvider = Depends(get_series_provider),
) -> GenreList:
    """Return genres with their stable provider identifiers."""
    return GenreList(genres=await series_provider.list_genre_options())


@router.get("/series/search", response_model=SeriesList)
async def search_series(
    q: Annotated[
        str,
        Query(
            min_length=MIN_SEARCH_LENGTH,
            max_length=MAX_SEARCH_LENGTH,
            pattern=r".*\S.*",
        ),
    ],
    limit: Annotated[int, Query(ge=1, le=MAX_CATALOG_RESULTS)] = 8,
    series_provider: SeriesProvider = Depends(get_series_provider),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> SeriesList:
    """Search verified series and enforce Miralune's release-date rules."""
    results = await series_provider.search_title(q.strip())
    return SeriesList(
        results=_eligible_results(
            results,
            clock=clock,
            settings=settings,
            limit=limit,
        )
    )


@router.get("/series/popular", response_model=SeriesList)
async def list_popular_series(
    limit: Annotated[int, Query(ge=1, le=MAX_CATALOG_RESULTS)] = 20,
    genre_id: Annotated[int | None, Query(alias="genreId", ge=1)] = None,
    series_provider: SeriesProvider = Depends(get_series_provider),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> SeriesList:
    """Return popular, eligible series, optionally restricted to one genre."""
    genres = await series_provider.list_genre_options()
    selected_genres: tuple[str, ...] = ()
    if genre_id is not None:
        selected = next((genre for genre in genres if genre.id == genre_id), None)
        if selected is None:
            raise HTTPException(status_code=422)
        selected_genres = (selected.name,)

    date_from, date_to = build_date_window(
        min_year=None,
        max_year=None,
        today=clock.today(),
        exclude_future=settings.exclude_future_releases,
    )
    discovery = await series_provider.discover(
        DiscoverCriteria(
            genres=selected_genres,
            date_from=date_from,
            date_to=date_to,
        )
    )
    return SeriesList(
        results=_eligible_results(
            discovery.series,
            clock=clock,
            settings=settings,
            limit=limit,
        )
    )


@router.get("/series/{source}/{series_id}", response_model=Series)
async def get_series_detail(
    source: str,
    series_id: str,
    series_provider: SeriesProvider = Depends(get_series_provider),
) -> Series:
    """Return a verified TMDB series detail."""
    if source != "tmdb" or not series_id.isdecimal():
        raise SeriesNotFound()

    series = await series_provider.get_detail(series_id)
    if series is None:
        raise SeriesNotFound()
    return series


def _eligible_results(
    series: list[Series],
    *,
    clock: Clock,
    settings: Settings,
    limit: int,
) -> list[Series]:
    eligible = [
        item
        for item in deduplicate_series(series)
        if is_series_eligible(
            item,
            today=clock.today(),
            exclude_future=settings.exclude_future_releases,
        )
    ]
    return eligible[:limit]
