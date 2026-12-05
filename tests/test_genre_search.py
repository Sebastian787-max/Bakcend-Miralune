"""Every-genre search first, then at most one any-genre search."""

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from test_recommendations_api import FakeConversationalProvider

from app.core.settings import Settings
from app.main import create_app
from app.schemas import Interpretation, Preferences
from app.services.dependencies import get_conversational_provider

API = "https://api.themoviedb.org/3"
DRAMA, CRIME, COMEDY = 18, 80, 35


def item(series_id: int, genre_ids: list[int]) -> dict:
    return {
        "id": series_id,
        "name": f"Serie {series_id}",
        "first_air_date": "2024-01-01",
        "genre_ids": genre_ids,
    }


def mock_tmdb(strict: list[dict], wide: list[dict]) -> respx.Route:
    respx.get(f"{API}/genre/tv/list").mock(
        return_value=httpx.Response(
            200,
            json={
                "genres": [
                    {"id": DRAMA, "name": "Drama"},
                    {"id": CRIME, "name": "Crimen"},
                    {"id": COMEDY, "name": "Comedia"},
                ]
            },
        )
    )

    def discover(request: httpx.Request) -> httpx.Response:
        wider = "|" in request.url.params.get("with_genres", "")
        return httpx.Response(200, json={"results": wide if wider else strict})

    return respx.get(f"{API}/discover/tv").mock(side_effect=discover)


def recommend(genres: list[str]) -> list[str]:
    application = create_app(
        Settings(
            _env_file=None, tmdb_read_token="test-token", anthropic_api_key="key"
        )
    )
    # The empty narrative triggers the fallback, which returns every candidate.
    provider = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(genres=genres, excluded_genres=["Comedia"]),
        )
    )
    application.dependency_overrides[get_conversational_provider] = lambda: provider
    with TestClient(application) as client:
        response = client.post("/api/recommendations", json={"message": "Series"})
    assert response.status_code == 200
    return [entry["series"]["id"] for entry in response.json()["recommendations"]]


@respx.mock
def test_short_results_add_one_any_genre_query() -> None:
    route = mock_tmdb(
        strict=[item(1, [DRAMA, CRIME])],
        wide=[item(1, [DRAMA, CRIME]), item(2, [DRAMA]), item(3, [CRIME, COMEDY])],
    )

    ids = recommend(["Drama", "Crimen"])

    assert ids == ["1", "2"]  # ranked, deduplicated, excluded genre removed
    queries = [call.request.url.params for call in route.calls]
    assert [query["with_genres"] for query in queries] == ["18,80", "18|80"]
    assert [query["without_genres"] for query in queries] == ["35", "35"]


@respx.mock
def test_enough_results_need_a_single_query() -> None:
    route = mock_tmdb(strict=[item(i, [DRAMA, CRIME]) for i in range(12)], wide=[])

    assert len(recommend(["Drama", "Crimen"])) == 12
    assert route.call_count == 1


@respx.mock
@pytest.mark.parametrize("genres", [[], ["Drama"]])
def test_fewer_than_two_genres_need_a_single_query(genres: list[str]) -> None:
    route = mock_tmdb(strict=[item(1, [DRAMA])], wide=[])

    recommend(genres)

    assert route.call_count == 1


@respx.mock
def test_never_more_than_two_discovery_queries_even_without_results() -> None:
    route = mock_tmdb(strict=[], wide=[])

    assert recommend(["Drama", "Crimen"]) == []
    assert route.call_count == 2
