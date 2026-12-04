"""Exclusions that TMDB cannot apply are announced, never claimed."""

import pytest
from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
    make_series,
)

from app.integrations.prompts import SYSTEM_PROMPT_WRITE
from app.schemas import (
    Interpretation,
    Narrative,
    NarrativeRecommendation,
    Preferences,
)

NOTICE = "No pude filtrar «terror» porque el catálogo no tiene ese género."


def post(discovered: list, ignored: list[str], selected: bool = True, body=None):
    conversational = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(),
            ignored_exclusions=ignored,
        ),
        narrative=Narrative(
            message="Opciones.",
            recommendations=[NarrativeRecommendation(id="a", reason="Ok.")]
            if selected
            else [],
        ),
    )
    client = make_client(FakeSeriesProvider(discovered=discovered), conversational)
    response = client.post(
        "/api/recommendations", json={"message": "Misterio", **(body or {})}
    )
    return response.json(), conversational


@pytest.mark.parametrize("selected", [True, False])
def test_notice_ends_the_message_also_in_the_fallback(selected: bool) -> None:
    payload, conversational = post(
        [make_series("a", "A")], ["terror"], selected=selected
    )

    assert payload["message"].endswith(f" {NOTICE}")
    assert conversational.write_context["unapplied_exclusions"] == ("terror",)


def test_notice_is_added_without_results() -> None:
    payload, _ = post([], ["terror"])

    assert payload["type"] == "no_results"
    assert payload["message"].endswith(NOTICE)


def test_request_and_message_exclusions_are_listed_once_each() -> None:
    payload, _ = post(
        [make_series("a", "A")],
        ["terror"],
        body={"preferences": {"excludedGenres": ["Terror", "gore", "Comedia"]}},
    )

    assert payload["message"] == (
        "Opciones. Excluí: Comedia. No pude filtrar «terror», «gore» porque el "
        "catálogo no tiene esos géneros."
    )


def test_applied_exclusions_are_stated_by_the_server() -> None:
    payload, _ = post(
        [make_series("a", "A")],
        [],
        body={"preferences": {"excludedGenres": ["Comedia", "Drama"]}},
    )

    assert payload["message"] == "Opciones. Excluí: Comedia, Drama."


def test_nothing_is_added_without_exclusions() -> None:
    payload, _ = post([make_series("a", "A")], [])

    assert payload["message"] == "Opciones."


def test_write_prompt_forbids_claiming_unapplied_exclusions() -> None:
    prompt = " ".join(SYSTEM_PROMPT_WRITE.split())

    assert "PROHIBIDO mencionar filtros, exclusiones o géneros excluidos" in prompt
