"""Provider adapters are shared across requests and closed on shutdown."""

import httpx
import respx
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.integrations.claude_client import ClaudeClient
from app.integrations.tmdb_client import TmdbClient
from app.main import create_app
from app.services.dependencies import (
    get_conversational_provider,
    get_series_provider,
)

API = "https://api.themoviedb.org/3"


def make_settings(anthropic_api_key: str | None = "test-key") -> Settings:
    return Settings(
        _env_file=None,
        tmdb_read_token="test-token",
        anthropic_api_key=anthropic_api_key,
    )


class FakeRequest:
    def __init__(self, application) -> None:
        self.app = application


def test_adapters_are_singletons_and_connections_close_on_shutdown() -> None:
    application = create_app(make_settings())
    request = FakeRequest(application)

    with TestClient(application):
        series = get_series_provider(request)
        conversational = get_conversational_provider(request)

        assert isinstance(series, TmdbClient)
        assert isinstance(conversational, ClaudeClient)
        assert get_series_provider(request) is series
        assert get_conversational_provider(request) is conversational
        assert not series._http_client.is_closed
        assert not conversational._client.is_closed()

    assert series._http_client.is_closed
    assert conversational._client.is_closed()


@respx.mock
def test_genre_cache_persists_between_requests() -> None:
    route = respx.get(f"{API}/genre/tv/list").mock(
        return_value=httpx.Response(
            200, json={"genres": [{"id": 18, "name": "Drama"}]}
        )
    )

    with TestClient(create_app(make_settings())) as client:
        first = client.get("/api/genres")
        second = client.get("/api/genres")

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert route.call_count == 1


@respx.mock
def test_failed_image_configuration_is_retried_then_cached() -> None:
    respx.get(f"{API}/search/tv").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 1,
                        "name": "Serie",
                        "first_air_date": "2024-01-01",
                        "poster_path": "/poster.jpg",
                    }
                ]
            },
        )
    )
    configuration = respx.get(f"{API}/configuration").mock(
        side_effect=[
            httpx.Response(500),
            httpx.Response(
                200,
                json={"images": {"secure_base_url": "https://image.test/p/"}},
            ),
        ]
    )

    with TestClient(create_app(make_settings())) as client:
        posters = [
            client.get("/api/series/search", params={"q": "serie"}).json()[
                "results"
            ][0]["posterUrl"]
            for _ in range(3)
        ]

    assert posters == [
        None,
        "https://image.test/p/w500/poster.jpg",
        "https://image.test/p/w500/poster.jpg",
    ]
    assert configuration.call_count == 2
