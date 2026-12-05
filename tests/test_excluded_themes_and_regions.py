"""Unknown exclusions are never searched, and regions must exist in TMDB."""

import httpx
import respx
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.integrations.claude_client import ClaudeClient
from app.main import create_app
from app.schemas import InterpretationToolOutput

API = "https://api.themoviedb.org/3"


def test_unknown_excluded_genre_never_becomes_a_theme() -> None:
    output = InterpretationToolOutput.model_validate(
        {
            "intent": "recommend",
            "preferences": {
                "genres": ["Piratas"],
                "excludedGenres": ["Terror", "Comedia"],
                # The model may also echo the exclusion as a theme.
                "themes": ["terror", "heist"],
            },
        }
    )

    result = ClaudeClient(None, Settings(_env_file=None))._normalize_interpretation(
        output,
        allowed_genres=["Comedia", "Drama"],
        min_year=2017,
        max_year=2026,
    )

    assert result.preferences.excluded_genres == ["Comedia"]
    assert result.themes == ["Piratas", "heist"]


@respx.mock
def test_watch_providers_reject_regions_unknown_to_tmdb() -> None:
    regions = respx.get(f"{API}/watch/providers/regions").mock(
        return_value=httpx.Response(
            200,
            json={"results": [{"iso_3166_1": "CO", "native_name": "Colombia"}]},
        )
    )
    providers = respx.get(f"{API}/tv/1/watch/providers").mock(
        return_value=httpx.Response(200, json={"results": {}})
    )
    application = create_app(Settings(_env_file=None, tmdb_read_token="token"))

    with TestClient(application) as client:
        unknown = client.get("/api/series/tmdb/1/watch-providers?region=ZZ")
        assert not providers.called
        known = client.get("/api/series/tmdb/1/watch-providers?region=CO")

    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "VALIDATION_ERROR"
    assert known.status_code == 200
    assert known.json() == {"region": "CO", "providers": [], "link": None}
    assert regions.call_count == 1
