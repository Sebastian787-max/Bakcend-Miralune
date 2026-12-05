"""Catalog and series-detail endpoints used by the frontend."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.clock import Clock, get_clock
from app.core.errors import SeriesNotFound
from app.core.settings import Settings
from app.recommendations.date_window import build_date_window
from app.recommendations.eligibility import is_series_eligible
from app.recommendations.filtering import deduplicate_series
from app.recommendations.year_range import MIN_RELEASE_YEAR, allowed_year_range
from app.schemas import (
    GenreList,
    Series,
    SeriesList,
    WatchProviders,
    WatchRegionList,
)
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
    year: Annotated[int | None, Query(ge=MIN_RELEASE_YEAR)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_CATALOG_RESULTS)] = 8,
    series_provider: SeriesProvider = Depends(get_series_provider),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> SeriesList:
    """Search verified series and enforce Miralune's release-date rules."""
    if year is not None and year > clock.today().year:
        raise HTTPException(status_code=422)
    if year is not None and year < allowed_year_range(clock.today())[0]:
        raise HTTPException(status_code=422)

    results = await series_provider.search_title(q.strip(), year=year)
    return SeriesList(
        results=_eligible_results(
            [
                item
                for item in results
                if year is None or item.first_air_date.year == year
            ],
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


@router.get(
    "/series/{source}/{series_id}/watch-providers",
    response_model=WatchProviders,
)
async def get_series_watch_providers(
    source: str,
    series_id: str,
    region: Annotated[str, Query(pattern=r"^[A-Z]{2}$")],
    series_provider: SeriesProvider = Depends(get_series_provider),
) -> WatchProviders:
    """Return streaming providers for a series in a selected region."""
    if source != "tmdb" or not series_id.isdecimal():
        raise SeriesNotFound()

    regions = await series_provider.list_watch_regions()
    if all(item.code != region for item in regions):
        raise HTTPException(status_code=422)
    return await series_provider.get_watch_providers(series_id, region)


@router.get("/watch-regions", response_model=WatchRegionList)
async def list_watch_regions(
    series_provider: SeriesProvider = Depends(get_series_provider),
) -> WatchRegionList:
    """Return countries supported by TMDB watch availability."""
    return WatchRegionList(regions=await series_provider.list_watch_regions())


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
