from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas import (
    Message,
    Preferences,
    RecommendationRequest,
    Series,
)
from app.schemas.limits import (
    CONTEXT_MAX_MESSAGES,
    DESCRIPTION_MAX_LENGTH,
    MESSAGE_MAX_LENGTH,
)


def test_contracts_serialize_with_camel_case_aliases() -> None:
    series = Series(
        id="series-1",
        source="tmdb",
        title="Example",
        original_title="Original",
        first_air_date=date(2024, 5, 1),
        genres=["Mystery"],
        poster_url="https://example.test/poster.jpg",
    )

    payload = series.model_dump(by_alias=True)

    assert payload["originalTitle"] == "Original"
    assert payload["firstAirDate"] == date(2024, 5, 1)
    assert payload["posterUrl"] == "https://example.test/poster.jpg"
    assert "original_title" not in payload


def test_optional_fields_are_none_when_absent() -> None:
    request = RecommendationRequest(message="Recommend something")

    assert request.preferences is None
    assert request.context is None
    assert request.model_dump()["preferences"] is None
    assert request.model_dump()["context"] is None


def test_year_range_rejects_inverted_values() -> None:
    with pytest.raises(ValidationError, match="minYear cannot be greater"):
        Preferences(min_year=2025, max_year=2020)


@pytest.mark.parametrize("message", ["", "x" * (MESSAGE_MAX_LENGTH + 1)])
def test_request_rejects_invalid_message_lengths(message: str) -> None:
    with pytest.raises(ValidationError):
        RecommendationRequest(message=message)


def test_description_limit_is_applied() -> None:
    with pytest.raises(ValidationError):
        Preferences(description="x" * (DESCRIPTION_MAX_LENGTH + 1))


def test_context_limit_is_applied() -> None:
    context = [
        Message(role="user", content=f"Message {index}")
        for index in range(CONTEXT_MAX_MESSAGES + 1)
    ]

    with pytest.raises(ValidationError):
        RecommendationRequest(message="Continue", context=context)


def test_snake_case_fields_can_populate_models() -> None:
    preferences = Preferences(
        min_year=2020,
        max_year=2024,
        excluded_genres=["Comedy"],
    )

    assert preferences.min_year == 2020
    assert preferences.excluded_genres == ["Comedy"]
