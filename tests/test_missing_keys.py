"""A missing or blank API key only breaks the routes that need that provider."""

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app

API = "https://api.themoviedb.org/3"
UNAVAILABLE = "PROVIDER_UNAVAILABLE"


def create_client(tmdb: str | None, anthropic: str | None) -> TestClient:
    return TestClient(
        create_app(
            Settings(
                _env_file=None,
                tmdb_read_token=tmdb,
                anthropic_api_key=anthropic,
            )
        )
    )


def mock_genres() -> respx.Route:
    return respx.get(f"{API}/genre/tv/list").mock(
        return_value=httpx.Response(
            200, json={"genres": [{"id": 18, "name": "Drama"}]}
        )
    )


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_blank_keys_are_treated_as_missing(blank: str | None) -> None:
    settings = Settings(
        _env_file=None, tmdb_read_token=blank, anthropic_api_key=blank
    )

    assert settings.tmdb_read_token is None
    assert settings.anthropic_api_key is None


@respx.mock
@pytest.mark.parametrize("missing", [None, "", "   "])
def test_without_claude_key_catalog_works_and_recommendations_fail(
    missing: str | None,
) -> None:
    mock_genres()

    with create_client("test-token", missing) as client:
        genres = client.get("/api/genres")
        recommendation = client.post(
            "/api/recommendations", json={"message": "Series de drama"}
        )

    assert genres.status_code == 200
    assert recommendation.status_code == 503
    assert recommendation.json()["error"]["code"] == UNAVAILABLE


@respx.mock
@pytest.mark.parametrize("missing", [None, "", "   "])
def test_without_tmdb_token_provider_routes_fail_without_calling_out(
    missing: str | None,
) -> None:
    route = mock_genres()

    with create_client(missing, "test-key") as client:
        responses = [
            client.get("/api/genres"),
            client.post("/api/recommendations", json={"message": "Drama"}),
        ]
        health = client.get("/health")

    for response in responses:
        assert response.status_code == 503
        assert response.json()["error"]["code"] == UNAVAILABLE
    assert health.status_code == 200
    assert not route.called


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("POST", "/api/recommendations", {"message": ""}),
        (
            "POST",
            "/api/recommendations",
            {"message": "Drama", "preferences": {"minYear": 2000}},
        ),
        ("GET", "/api/series/popular?limit=0", None),
        ("GET", "/api/series/search", None),
    ],
)
def test_invalid_requests_answer_422_without_any_key(
    method: str,
    url: str,
    body: dict[str, object] | None,
) -> None:
    with create_client(None, None) as client:
        response = client.request(method, url, json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@respx.mock
def test_health_does_not_contact_providers() -> None:
    with create_client(None, None) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert not respx.calls
