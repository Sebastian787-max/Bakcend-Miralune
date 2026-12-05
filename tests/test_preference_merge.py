"""One test per merge rule between request filters and interpreted preferences."""

from datetime import date

import pytest
from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
)

from app.recommendations.preference_merge import merge_preferences
from app.schemas import Interpretation, Preferences

GENRES = ["Drama", "Comedia", "Misterio", "Crimen"]


def merge(requested: dict, interpreted: dict) -> Preferences:
    return merge_preferences(
        Preferences(**requested), Preferences(**interpreted), GENRES
    )[0]


def test_without_request_preferences_the_interpretation_is_kept() -> None:
    interpreted = Preferences(genres=["Drama"], min_year=2020)

    assert merge_preferences(None, interpreted, GENRES) == (interpreted, ())


def test_interpreted_genres_win() -> None:
    assert merge({"genres": ["Drama"]}, {"genres": ["Comedia"]}).genres == ["Comedia"]


def test_request_genres_fill_an_empty_interpretation() -> None:
    assert merge({"genres": ["Suspenso"]}, {}).genres == ["Misterio"]


def test_unknown_request_genre_becomes_a_theme() -> None:
    merged, themes = merge_preferences(
        Preferences(genres=["Piratas"]), Preferences(), GENRES
    )

    assert (merged.genres, themes) == ([], ("Piratas",))


def test_exclusions_from_both_sources_are_added() -> None:
    merged = merge({"excluded_genres": ["Drama"]}, {"excluded_genres": ["Crimen"]})

    assert merged.excluded_genres == ["Crimen", "Drama"]


def test_interpreted_inclusion_beats_requested_exclusion() -> None:
    merged = merge({"excluded_genres": ["Drama"]}, {"genres": ["Drama"]})

    assert (merged.genres, merged.excluded_genres) == (["Drama"], [])


def test_interpreted_exclusion_beats_requested_inclusion() -> None:
    merged = merge(
        {"genres": ["Drama", "Comedia"]}, {"excluded_genres": ["Drama"]}
    )

    assert (merged.genres, merged.excluded_genres) == (["Comedia"], ["Drama"])


@pytest.mark.parametrize(
    ("requested", "interpreted", "expected"),
    [
        ((2019, None), (None, 2023), (2019, 2023)),
        ((2018, 2022), (2020, 2024), (2020, 2024)),
        ((2018, 2022), (None, None), (2018, 2022)),
        # Crossed bounds: the one coming from the request is dropped.
        ((2022, None), (None, 2020), (None, 2020)),
        ((None, 2019), (2021, None), (2021, None)),
    ],
)
def test_year_bounds_merge_independently(requested, interpreted, expected) -> None:
    merged = merge(
        {"min_year": requested[0], "max_year": requested[1]},
        {"min_year": interpreted[0], "max_year": interpreted[1]},
    )

    assert (merged.min_year, merged.max_year) == expected


@pytest.mark.parametrize(
    ("interpreted", "expected"),
    [("Del mensaje", "Del mensaje"), (None, "De la solicitud")],
)
def test_interpreted_description_wins_when_present(interpreted, expected) -> None:
    merged = merge(
        {"description": "De la solicitud"}, {"description": interpreted}
    )

    assert merged.description == expected


def test_endpoint_searches_and_returns_the_merged_preferences() -> None:
    series_provider = FakeSeriesProvider()
    conversational_provider = FakeConversationalProvider(
        interpretation=Interpretation(intent="recommend", preferences=Preferences())
    )

    response = make_client(series_provider, conversational_provider).post(
        "/api/recommendations",
        json={
            "message": "Algo nuevo",
            "preferences": {"genres": ["Drama"], "minYear": 2020},
        },
    )

    assert response.json()["preferences"]["genres"] == ["Drama"]
    assert response.json()["preferences"]["minYear"] == 2020
    assert series_provider.criteria is not None
    assert series_provider.criteria.genres == ("Drama",)
    assert series_provider.criteria.date_from == date(2020, 1, 1)
