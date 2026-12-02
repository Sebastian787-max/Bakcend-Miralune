from datetime import date

import httpx
import pytest
import respx

from app.core.errors import (
    InvalidProviderResponse,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
    SeriesNotFound,
)
from app.core.settings import Settings
from app.integrations.tmdb_client import TmdbClient
from app.services.ports import DiscoverCriteria, KeywordMatch

TMDB_TOKEN = "private-test-token"


def tmdb_settings(**values: object) -> Settings:
    return Settings(tmdb_read_token=TMDB_TOKEN, **values)


def series_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": 123,
        "name": "Verified Series",
        "original_name": "Verified Series",
        "first_air_date": "2022-04-05",
        "genre_ids": [18],
        "overview": "A verified synopsis.",
        "poster_path": None,
        "vote_average": 8.5,
        "vote_count": 100,
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_search_normalizes_valid_series_without_network() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )
            route = mocked.get("/search/tv").respond(
                json={"results": [series_payload()]}
            )

            client = TmdbClient(http_client, tmdb_settings())
            series = await client.search_title("Verified Series")

    assert len(series) == 1
    assert series[0].model_dump() == {
        "id": "123",
        "source": "tmdb",
        "title": "Verified Series",
        "original_title": "Verified Series",
        "first_air_date": date(2022, 4, 5),
        "genres": ["Drama"],
        "synopsis": "A verified synopsis.",
        "poster_url": None,
        "rating": 8.5,
        "source_url": "https://www.themoviedb.org/tv/123",
    }
    assert route.calls[0].request.headers["Authorization"] == (
        f"Bearer {TMDB_TOKEN}"
    )


@pytest.mark.asyncio
async def test_search_prefers_spanish_translation_for_non_latin_title() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(
                            name="スペシャル・オプス",
                            original_name="スペシャル・オプス",
                            original_language="ja",
                        )
                    ]
                }
            )
            translations = mocked.get("/tv/123/translations").respond(
                json={
                    "translations": [
                        {
                            "iso_639_1": "es",
                            "iso_3166_1": "MX",
                            "data": {"name": "Operaciones especiales"},
                        },
                        {
                            "iso_639_1": "es",
                            "iso_3166_1": "ES",
                            "data": {"name": "Operaciones especiales"},
                        },
                        {
                            "iso_639_1": "en",
                            "iso_3166_1": "US",
                            "data": {"name": "Special Ops"},
                        },
                    ]
                }
            )
            client = TmdbClient(http_client, tmdb_settings())

            series = await client.search_title("Special Ops")

    assert series[0].title == "Operaciones especiales"
    assert series[0].original_title == "スペシャル・オプス"
    assert translations.call_count == 1


@pytest.mark.asyncio
async def test_search_uses_english_translation_when_spanish_is_unavailable() -> None:
    original_title = "กฎหลังเที่ยงคืน"
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(
                            name=original_title,
                            original_name=original_title,
                            original_language="th",
                        )
                    ]
                }
            )
            translations = mocked.get("/tv/123/translations").respond(
                json={
                    "translations": [
                        {
                            "iso_639_1": "th",
                            "iso_3166_1": "TH",
                            "data": {"name": original_title},
                        },
                        {
                            "iso_639_1": "es",
                            "iso_3166_1": "ES",
                            "data": {"name": original_title},
                        },
                        {
                            "iso_639_1": "en",
                            "iso_3166_1": "US",
                            "data": {"name": "The Rules"},
                        },
                    ]
                }
            )
            client = TmdbClient(http_client, tmdb_settings())

            series = await client.search_title("The Rules")

    assert series[0].title == "The Rules"
    assert series[0].original_title == original_title
    assert translations.call_count == 1


@pytest.mark.asyncio
async def test_search_can_filter_by_first_air_year() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            route = mocked.get(
                "/search/tv",
                params={
                    "query": "Verified Series",
                    "language": "es-ES",
                    "first_air_date_year": 2024,
                },
            ).respond(json={"results": []})
            client = TmdbClient(http_client, tmdb_settings())

            await client.search_title("Verified Series", year=2024)

    assert route.call_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first_air_date",
    [None, "", "not-a-date"],
)
async def test_series_without_valid_first_air_date_are_discarded(
    first_air_date: object,
) -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(first_air_date=first_air_date),
                    ]
                }
            )

            client = TmdbClient(http_client, tmdb_settings())
            result = await client.search_title("Invalid date")

    assert result == []


@pytest.mark.asyncio
async def test_missing_optional_values_remain_none() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(
                            genre_ids=[],
                            overview=" ",
                            vote_count=0,
                        )
                    ]
                }
            )
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )

            client = TmdbClient(http_client, tmdb_settings())
            result = await client.search_title("No optional metadata")

    assert result[0].synopsis is None
    assert result[0].poster_url is None
    assert result[0].rating is None


@pytest.mark.asyncio
async def test_image_configuration_failure_leaves_poster_none() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(poster_path="/poster.jpg"),
                    ]
                }
            )
            mocked.get("/configuration").respond(status_code=503)

            client = TmdbClient(http_client, tmdb_settings())
            result = await client.search_title("Poster unavailable")

    assert result[0].poster_url is None


@pytest.mark.asyncio
async def test_discover_resolves_genres_keywords_and_dates() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            genre_route = mocked.get("/genre/tv/list").respond(
                json={
                    "genres": [
                        {"id": 18, "name": "Drama"},
                        {"id": 35, "name": "Comedia"},
                    ]
                }
            )
            keyword_one = mocked.get(
                "/search/keyword",
                params={"query": "viajes en el tiempo"},
            ).respond(
                json={"results": [{"id": 900, "name": "viajes en el tiempo"}]}
            )
            keyword_two = mocked.get(
                "/search/keyword",
                params={"query": "misterio"},
            ).respond(
                json={"results": [{"id": 901, "name": "misterio"}]}
            )
            discover_route = mocked.get("/discover/tv").respond(
                json={"results": []}
            )

            client = TmdbClient(
                http_client,
                tmdb_settings(tmdb_vote_count_gte=25),
            )
            criteria = DiscoverCriteria(
                genres=("Drama",),
                excluded_genres=("Comedia",),
                themes=("viajes en el tiempo", "misterio"),
                date_from=date(2017, 1, 1),
                date_to=date(2026, 12, 31),
                page=2,
            )

            result = await client.discover(criteria)
            await client.list_genres()

    query = discover_route.calls[0].request.url.params
    assert query["with_genres"] == "18"
    assert query["without_genres"] == "35"
    assert query["with_keywords"] == "900|901"
    assert query["first_air_date.gte"] == "2017-01-01"
    assert query["first_air_date.lte"] == "2026-12-31"
    assert query["language"] == "es-ES"
    assert query["sort_by"] == "popularity.desc"
    assert query["vote_count.gte"] == "25"
    assert query["page"] == "2"
    assert genre_route.call_count == 1
    assert keyword_one.call_count == 1
    assert keyword_two.call_count == 1
    assert result.keyword_matches == [
        KeywordMatch("viajes en el tiempo", 900, "viajes en el tiempo", True),
        KeywordMatch("misterio", 901, "misterio", True),
    ]
    assert result.unresolved_themes == []
    assert result.series == []


@pytest.mark.asyncio
async def test_discover_reports_fallback_and_unresolved_keywords() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get(
                "/search/keyword",
                params={"query": "heist adjacent"},
            ).respond(json={"results": [{"id": 100, "name": "heist"}]})
            mocked.get(
                "/search/keyword",
                params={"query": "zzzxqwv"},
            ).respond(json={"results": []})
            discover_route = mocked.get("/discover/tv").respond(
                json={"results": []}
            )

            client = TmdbClient(http_client, tmdb_settings())
            result = await client.discover(
                DiscoverCriteria(themes=("heist adjacent", "zzzxqwv"))
            )

    assert discover_route.calls[0].request.url.params["with_keywords"] == "100"
    assert result.keyword_matches == [
        KeywordMatch("heist adjacent", 100, "heist", False)
    ]
    assert result.unresolved_themes == ["zzzxqwv"]


@pytest.mark.asyncio
async def test_poster_url_uses_cached_image_configuration() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/genre/tv/list").respond(
                json={"genres": [{"id": 18, "name": "Drama"}]}
            )
            mocked.get("/search/tv").respond(
                json={
                    "results": [
                        series_payload(id=123, poster_path="/one.jpg"),
                        series_payload(id=124, poster_path="/two.jpg"),
                    ]
                }
            )
            configuration_route = mocked.get("/configuration").respond(
                json={
                    "images": {
                        "secure_base_url": "https://image.tmdb.org/t/p/",
                    }
                }
            )

            client = TmdbClient(http_client, tmdb_settings())
            result = await client.search_title("Posters")

    assert result[0].poster_url == "https://image.tmdb.org/t/p/w500/one.jpg"
    assert result[1].poster_url == "https://image.tmdb.org/t/p/w500/two.jpg"
    assert configuration_route.call_count == 1


@pytest.mark.asyncio
async def test_timeout_is_mapped_without_exposing_token() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/search/tv").mock(
                side_effect=httpx.ReadTimeout("sensitive timeout")
            )
            client = TmdbClient(http_client, tmdb_settings())

            with pytest.raises(ProviderTimeout) as error:
                await client.search_title("private input")

    assert TMDB_TOKEN not in str(error.value)
    assert "private input" not in str(error.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (429, RateLimited),
        (401, ProviderUnavailable),
        (503, ProviderUnavailable),
    ],
)
async def test_provider_statuses_are_mapped(
    status_code: int,
    error_type: type[Exception],
) -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/search/tv").respond(status_code=status_code)
            client = TmdbClient(http_client, tmdb_settings())

            with pytest.raises(error_type) as error:
                await client.search_title("private input")

    assert TMDB_TOKEN not in str(error.value)
    assert "private input" not in str(error.value)


@pytest.mark.asyncio
async def test_detail_not_found_is_mapped() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/tv/999").respond(status_code=404)
            client = TmdbClient(http_client, tmdb_settings())

            with pytest.raises(SeriesNotFound):
                await client.get_detail("999")


@pytest.mark.asyncio
async def test_watch_providers_returns_services_for_requested_region() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/configuration").respond(
                json={
                    "images": {
                        "secure_base_url": "https://image.tmdb.org/t/p/"
                    }
                }
            )
            route = mocked.get("/tv/123/watch/providers").respond(
                json={
                    "results": {
                        "MX": {
                            "link": "https://www.themoviedb.org/tv/123/watch",
                            "flatrate": [
                                {
                                    "provider_name": "Netflix",
                                    "logo_path": "/netflix.png",
                                },
                            ],
                            "free": [{"provider_name": "Netflix"}],
                            "ads": [],
                        },
                        "CO": {"flatrate": [{"provider_name": "Max"}]},
                    }
                }
            )
            client = TmdbClient(http_client, tmdb_settings())

            providers = await client.get_watch_providers("123", "MX")

    assert providers.model_dump() == {
        "region": "MX",
        "providers": [
            {
                "name": "Netflix",
                "logo_url": "https://image.tmdb.org/t/p/w92/netflix.png",
            }
        ],
        "link": "https://www.themoviedb.org/tv/123/watch",
    }
    assert route.calls[0].request.headers["Authorization"] == (
        f"Bearer {TMDB_TOKEN}"
    )


@pytest.mark.asyncio
async def test_watch_providers_reports_empty_region_without_inventing_services() -> (
    None
):
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/tv/123/watch/providers").respond(
                json={"results": {"US": {"flatrate": []}}}
            )
            client = TmdbClient(http_client, tmdb_settings())

            providers = await client.get_watch_providers("123", "PE")

    assert providers.providers == []
    assert providers.link is None


@pytest.mark.asyncio
async def test_list_watch_regions_normalizes_tmdb_country_data() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            route = mocked.get(
                "/watch/providers/regions",
                params={"language": "es-ES"},
            ).respond(
                json={
                    "results": [
                        {
                            "iso_3166_1": "CO",
                            "english_name": "Colombia",
                            "native_name": "Colombia",
                        },
                        {
                            "iso_3166_1": "MX",
                            "english_name": "Mexico",
                            "native_name": "México",
                        },
                    ]
                }
            )
            client = TmdbClient(http_client, tmdb_settings())

            regions = await client.list_watch_regions()

    assert [(region.code, region.name) for region in regions] == [
        ("CO", "Colombia"),
        ("MX", "México"),
    ]
    assert route.call_count == 1

@pytest.mark.asyncio
async def test_invalid_json_and_structure_are_rejected() -> None:
    async with httpx.AsyncClient() as http_client:
        with respx.mock(base_url=TmdbClient.BASE_URL) as mocked:
            mocked.get("/search/tv").respond(content="{invalid")
            client = TmdbClient(http_client, tmdb_settings())
            with pytest.raises(InvalidProviderResponse):
                await client.search_title("Invalid JSON")

            mocked.get("/search/tv").respond(json={"unexpected": []})
            with pytest.raises(InvalidProviderResponse):
                await client.search_title("Unexpected structure")


@pytest.mark.asyncio
@pytest.mark.integration
async def test_real_tmdb_configuration_is_available() -> None:
    settings = Settings()
    if settings.tmdb_read_token is None:
        pytest.skip("TMDB_READ_TOKEN is not configured")

    async with httpx.AsyncClient() as http_client:
        client = TmdbClient(
            http_client,
            settings,
        )
        genres = await client.list_genres()

    assert genres
