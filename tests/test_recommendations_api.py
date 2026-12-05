from datetime import date

from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.recommendations.ranking import RankedSeries
from app.schemas import (
    Genre,
    Interpretation,
    Message,
    Narrative,
    NarrativeRecommendation,
    Preferences,
    Series,
    WatchProviders,
    WatchRegion,
)
from app.services.dependencies import (
    get_conversational_provider,
    get_series_provider,
)
from app.services.ports import DiscoverCriteria, DiscoverResult


class FixedClock:
    def today(self) -> date:
        return date(2026, 12, 1)


def make_series(
    series_id: str,
    title: str,
    *,
    year: int = 2024,
    genres: list[str] | None = None,
) -> Series:
    return Series(
        id=series_id,
        source="tmdb",
        title=title,
        first_air_date=date(year, 1, 1),
        genres=genres or ["Misterio"],
        synopsis="Viajes temporales y secretos.",
        rating=8.0,
    )


class FakeSeriesProvider:
    def __init__(
        self,
        discovered: list[Series] | None = None,
        searched: dict[str, list[Series]] | None = None,
    ) -> None:
        self.discovered = discovered or []
        self.searched = searched or {}
        self.criteria: DiscoverCriteria | None = None
        self.searched_titles: list[str] = []

    async def list_genres(self) -> list[str]:
        return ["Drama", "Misterio", "Comedia"]

    async def list_genre_options(self) -> list[Genre]:
        return [
            Genre(id=18, name="Drama"),
            Genre(id=9648, name="Misterio"),
        ]

    async def discover(self, criteria: DiscoverCriteria) -> DiscoverResult:
        self.criteria = criteria
        return DiscoverResult(
            series=self.discovered,
            keyword_matches=[],
            unresolved_themes=[],
        )

    async def search_title(
        self,
        title: str,
        year: int | None = None,
    ) -> list[Series]:
        self.searched_titles.append(title)
        return self.searched.get(title, [])

    async def get_watch_providers(
        self,
        series_id: str,
        region: str,
    ) -> WatchProviders:
        return WatchProviders(region=region, providers=[])

    async def list_watch_regions(self) -> list[WatchRegion]:
        return []


class FakeConversationalProvider:
    def __init__(
        self,
        interpretation: Interpretation | None = None,
        narrative: Narrative | None = None,
    ) -> None:
        self.interpretation = interpretation or Interpretation(
            intent="recommend",
            preferences=Preferences(genres=["Misterio"]),
            themes=["time travel"],
        )
        self.narrative = narrative or Narrative(
            message="Encontré una serie que encaja.",
            recommendations=[],
        )
        self.interpret_calls: list[dict[str, object]] = []
        self.ranked_candidates: list[RankedSeries] | None = None

    async def interpret(
        self,
        message: str,
        context: list[Message],
        previous_preferences: Preferences | None,
        allowed_genres: list[str],
        min_year: int,
        max_year: int,
    ) -> Interpretation:
        self.interpret_calls.append(
            {
                "message": message,
                "context": context,
                "previous_preferences": previous_preferences,
                "allowed_genres": allowed_genres,
                "min_year": min_year,
                "max_year": max_year,
            }
        )
        return self.interpretation

    async def write(
        self,
        preferences: Preferences,
        ranked_candidates: list[RankedSeries],
        max_results: int,
        **context: object,
    ) -> Narrative:
        self.write_context = context
        self.ranked_candidates = ranked_candidates
        return self.narrative


def make_client(
    series_provider: FakeSeriesProvider,
    conversational_provider: FakeConversationalProvider,
) -> TestClient:
    application = create_app(
        settings=Settings(
            tmdb_read_token="test-token",
            anthropic_api_key="test-key",
        ),
        clock=FixedClock(),
    )
    application.dependency_overrides[get_series_provider] = lambda: series_provider
    application.dependency_overrides[get_conversational_provider] = lambda: (
        conversational_provider
    )
    return TestClient(application)


def test_recommendations_use_verified_candidates_and_preference_filters() -> None:
    matched = make_series("matched", "Serie temporal", genres=["Misterio"])
    series_provider = FakeSeriesProvider(
        discovered=[
            matched,
            make_series("old", "Serie antigua", year=2016),
            make_series("excluded", "Comedia", genres=["Comedia"]),
        ]
    )
    conversational_provider = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(
                genres=["Misterio"],
                excluded_genres=["Comedia"],
                min_year=2020,
                max_year=2025,
            ),
            themes=["time travel"],
        ),
        narrative=Narrative(
            message="Esta serie combina misterio y viajes temporales.",
            recommendations=[
                NarrativeRecommendation(
                    id="matched",
                    reason="Incluye misterio y viajes temporales.",
                ),
                NarrativeRecommendation(
                    id="unverified",
                    reason="No debe salir del catálogo.",
                ),
            ],
        ),
    )

    response = make_client(
        series_provider,
        conversational_provider,
    ).post(
        "/api/recommendations",
        json={"message": "Quiero misterio con viajes temporales"},
    )

    assert response.status_code == 200
    assert response.json()["type"] == "recommendations"
    assert [item["series"]["id"] for item in response.json()["recommendations"]] == [
        "matched"
    ]
    assert series_provider.criteria is not None
    assert series_provider.criteria.genres == ("Misterio",)
    assert series_provider.criteria.excluded_genres == ("Comedia",)
    assert series_provider.criteria.date_from == date(2020, 1, 1)
    assert series_provider.criteria.date_to == date(2025, 12, 31)


def test_broad_recommendations_return_twelve_varied_candidates() -> None:
    candidates = [
        make_series("crime-a", "A crime", genres=["Crimen", "Drama"]),
        make_series("crime-b", "B crime", genres=["Crimen", "Drama"]),
        make_series("comedy", "C comedy", genres=["Comedia"]),
        make_series("mystery", "D mystery", genres=["Misterio"]),
        make_series("fantasy", "E fantasy", genres=["Fantasía"]),
        *[
            make_series(
                f"extra-{index}",
                f"F extra {index}",
                genres=["Drama"],
            )
            for index in range(8)
        ],
    ]
    series_provider = FakeSeriesProvider(discovered=candidates)
    conversational_provider = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(),
            themes=[],
        ),
        narrative=Narrative(
            message="Encontré varias opciones.",
            recommendations=[
                NarrativeRecommendation(
                    id=series.id,
                    reason="Serie verificada.",
                )
                for series in candidates[:12]
            ],
        ),
    )

    response = make_client(
        series_provider,
        conversational_provider,
    ).post(
        "/api/recommendations",
        json={
            "message": "Recomiéndame series de televisión populares y bien valoradas."
        },
    )

    assert response.status_code == 200
    assert len(response.json()["recommendations"]) == 12
    assert [
        item["series"]["id"]
        for item in response.json()["recommendations"][:4]
    ] == ["crime-a", "comedy", "mystery", "fantasy"]
    assert conversational_provider.ranked_candidates is not None
    first_genres = {
        genre
        for candidate in conversational_provider.ranked_candidates[:4]
        for genre in candidate.series.genres
    }
    assert len(first_genres) >= 4


def test_clarification_skips_discovery_and_returns_question() -> None:
    series_provider = FakeSeriesProvider()
    conversational_provider = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="clarify",
            clarification_question="¿Prefieres misterio o comedia?",
            preferences=Preferences(),
        )
    )

    response = make_client(
        series_provider,
        conversational_provider,
    ).post(
        "/api/recommendations",
        json={"message": "Quiero misterio, pero no misterio"},
    )

    assert response.status_code == 200
    assert response.json()["type"] == "clarification"
    assert response.json()["message"] == "¿Prefieres misterio o comedia?"
    assert series_provider.criteria is None
    assert conversational_provider.ranked_candidates is None


def test_similar_titles_are_searched_but_not_recommended_as_themselves() -> None:
    similar = make_series("similar", "Otra serie")
    series_provider = FakeSeriesProvider(
        discovered=[make_series("seed", "Serie base"), similar],
        searched={
            "Serie base": [
                make_series("seed", "Serie base"),
                make_series("namesake", "Serie base: el regreso"),
            ]
        },
    )
    conversational_provider = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(genres=["Misterio"]),
            similar_to=["Serie base"],
        ),
        narrative=Narrative(
            message="Encontré una serie parecida.",
            recommendations=[
                NarrativeRecommendation(
                    id="similar",
                    reason="Comparte el género de misterio.",
                )
            ],
        ),
    )

    response = make_client(
        series_provider,
        conversational_provider,
    ).post(
        "/api/recommendations",
        json={"message": "Quiero series parecidas a Serie base"},
    )

    assert response.status_code == 200
    assert series_provider.searched_titles == ["Serie base"]
    assert [item["series"]["id"] for item in response.json()["recommendations"]] == [
        "similar"
    ]
    assert conversational_provider.ranked_candidates is not None
    assert [item.series.id for item in conversational_provider.ranked_candidates] == [
        "similar"
    ]


def test_no_matching_candidates_returns_no_results_without_narration() -> None:
    series_provider = FakeSeriesProvider()
    conversational_provider = FakeConversationalProvider()

    response = make_client(
        series_provider,
        conversational_provider,
    ).post(
        "/api/recommendations",
        json={"message": "Quiero misterio con viajes temporales"},
    )

    assert response.status_code == 200
    assert response.json()["type"] == "no_results"
    assert response.json()["recommendations"] == []
    assert conversational_provider.ranked_candidates is None
