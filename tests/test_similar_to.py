"""Reference titles identify a series; its genres build the candidates."""

import json

import pytest
from test_claude_client import FakeAnthropic, settings
from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
    make_series,
)

from app.integrations.claude_client import ClaudeClient
from app.schemas import Interpretation, Preferences

REFERENCE = make_series("dark", "Dark", genres=["Drama", "Misterio", "Crimen"])
NAMESAKE = make_series("winds", "Dark Winds", genres=["Drama"])


def run(
    searched: list,
    discovered: list,
    preferences: Preferences | None = None,
) -> tuple[FakeSeriesProvider, list[str]]:
    series_provider = FakeSeriesProvider(
        discovered=discovered, searched={"Dark": searched}
    )
    conversational = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=preferences or Preferences(),
            similar_to=["Dark"],
        )
    )
    payload = (
        make_client(series_provider, conversational)
        .post("/api/recommendations", json={"message": "Parecidas a Dark"})
        .json()
    )
    return series_provider, [
        item["series"]["id"] for item in payload["recommendations"]
    ]


def test_exact_title_is_the_reference_and_its_genres_drive_the_search() -> None:
    other = make_series("other", "Otra", genres=["Misterio"])

    provider, ids = run([NAMESAKE, REFERENCE], [REFERENCE, other])

    assert provider.criteria is not None
    assert provider.criteria.genres == ("Drama", "Misterio", "Crimen")
    assert ids == ["other"]  # neither the namesake nor the reference itself


def test_top_result_is_the_reference_without_an_exact_title() -> None:
    provider, _ = run([NAMESAKE], [])

    assert provider.criteria is not None
    assert provider.criteria.genres == ("Drama",)


def test_reference_title_and_genres_reach_the_writer() -> None:
    conversational = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend", preferences=Preferences(), similar_to=["Dark"]
        )
    )
    provider = FakeSeriesProvider(
        discovered=[make_series("other", "Otra", genres=["Drama"])],
        searched={"Dark": [REFERENCE]},
    )

    make_client(provider, conversational).post(
        "/api/recommendations", json={"message": "Parecidas a Dark"}
    )

    assert conversational.write_context["references"] == (REFERENCE,)
    assert provider.searched_titles == ["Dark"]


@pytest.mark.asyncio
async def test_writer_prompt_carries_only_title_and_genres_of_references() -> None:
    fake = FakeAnthropic([{"message": "Ok.", "recommendations": []}])

    await ClaudeClient(fake, settings()).write(
        Preferences(), [], 12, references=(REFERENCE,)
    )

    prompt = fake.messages.calls[0]["messages"][0]["content"]
    block = prompt.split("<referencias>")[1].split("</referencias>")[0]
    assert json.loads(block) == [
        {"title": "Dark", "genres": ["Drama", "Misterio", "Crimen"]}
    ]


def test_excluded_genres_are_not_searched() -> None:
    provider, _ = run([REFERENCE], [], Preferences(excluded_genres=["Crimen"]))

    assert provider.criteria is not None
    assert provider.criteria.genres == ("Drama", "Misterio")


@pytest.mark.parametrize("genres", [[], ["Comedia"]])
def test_unknown_reference_uses_preferred_genres(genres: list[str]) -> None:
    provider, _ = run([], [], Preferences(genres=genres))

    assert provider.criteria is not None
    assert provider.criteria.genres == tuple(genres)
