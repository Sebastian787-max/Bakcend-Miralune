from datetime import date

from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.schemas import Genre, Series
from app.services.dependencies import get_series_provider
from app.services.ports import DiscoverCriteria, DiscoverResult


class FixedClock:
    def today(self) -> date:
        return date(2026, 12, 1)


def make_series(series_id: str, year: int) -> Series:
    return Series(
        id=series_id,
        source="tmdb",
        title=f"Series {series_id}",
        first_air_date=date(year, 1, 2),
        genres=["Drama"],
    )


class FakeSeriesProvider:
    def __init__(self) -> None:
        self.genres = [Genre(id=18, name="Drama"), Genre(id=9648, name="Misterio")]
        self.search_results = [
            make_series("old", 2016),
            make_series("first", 2024),
            make_series("future", 2027),
            make_series("second", 2025),
        ]
        self.popular_results = [
            make_series("old", 2016),
            make_series("popular", 2024),
        ]
        self.searched_title: str | None = None
        self.discover_criteria: DiscoverCriteria | None = None

    async def list_genres(self) -> list[str]:
        return [genre.name for genre in self.genres]

    async def list_genre_options(self) -> list[Genre]:
        return self.genres

    async def search_title(self, title: str) -> list[Series]:
        self.searched_title = title
        return self.search_results

    async def get_detail(self, series_id: str) -> Series | None:
        if series_id == "404":
            return None
        return make_series(series_id, 2024)

    async def discover(self, criteria: DiscoverCriteria) -> DiscoverResult:
        self.discover_criteria = criteria
        return DiscoverResult(
            series=self.popular_results,
            keyword_matches=[],
            unresolved_themes=[],
        )


def make_client(
    provider: FakeSeriesProvider,
) -> TestClient:
    application = create_app(
        settings=Settings(
            tmdb_read_token="test-token",
            cors_origins="http://localhost:5173",
        ),
        clock=FixedClock(),
    )
    application.dependency_overrides[get_series_provider] = lambda: provider
    return TestClient(application)


def test_genres_return_provider_ids_and_names() -> None:
    provider = FakeSeriesProvider()

    response = make_client(provider).get("/api/genres")

    assert response.status_code == 200
    assert response.json() == {
        "genres": [
            {"id": 18, "name": "Drama"},
            {"id": 9648, "name": "Misterio"},
        ]
    }


def test_search_trims_query_and_filters_release_years_and_limit() -> None:
    provider = FakeSeriesProvider()

    response = make_client(provider).get(
        "/api/series/search",
        params={"q": "  mystery  ", "limit": 1},
    )

    assert response.status_code == 200
    assert provider.searched_title == "mystery"
    assert [item["id"] for item in response.json()["results"]] == ["first"]


def test_search_rejects_blank_query_with_safe_error_envelope() -> None:
    response = make_client(FakeSeriesProvider()).get(
        "/api/series/search",
        params={"q": "   "},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_popular_filters_by_genre_and_allowed_release_dates() -> None:
    provider = FakeSeriesProvider()

    response = make_client(provider).get(
        "/api/series/popular",
        params={"genreId": 9648, "limit": 1},
    )

    assert response.status_code == 200
    assert provider.discover_criteria is not None
    assert provider.discover_criteria.genres == ("Misterio",)
    assert provider.discover_criteria.date_from == date(2017, 1, 1)
    assert provider.discover_criteria.date_to == date(2026, 12, 1)
    assert [item["id"] for item in response.json()["results"]] == ["popular"]


def test_popular_rejects_unknown_genre_ids() -> None:
    response = make_client(FakeSeriesProvider()).get(
        "/api/series/popular",
        params={"genreId": 999},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_detail_returns_series_and_maps_missing_detail_to_404() -> None:
    client = make_client(FakeSeriesProvider())

    found = client.get("/api/series/tmdb/123")
    missing = client.get("/api/series/tmdb/404")
    unsupported_source = client.get("/api/series/other/123")

    assert found.status_code == 200
    assert found.json()["id"] == "123"
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "SERIES_NOT_FOUND"
    assert unsupported_source.status_code == 404
    assert unsupported_source.json()["error"]["code"] == "SERIES_NOT_FOUND"
