"""Provider failures: errors from interpret, deterministic fallback for write."""

import pytest
from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
    make_series,
)

from app.core.errors import (
    InvalidProviderResponse,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
)
from app.recommendations.fallback import (
    FALLBACK_MESSAGE,
    GENERIC_REASON,
    describe_match,
)
from app.recommendations.ranking import MatchReason
from app.schemas import (
    Interpretation,
    Narrative,
    NarrativeRecommendation,
    Preferences,
)


class FailingConversationalProvider(FakeConversationalProvider):
    def __init__(
        self,
        *,
        interpret_error: Exception | None = None,
        write_error: Exception | None = None,
        interpretation: Interpretation | None = None,
    ) -> None:
        super().__init__(interpretation=interpretation)
        self.interpret_error = interpret_error
        self.write_error = write_error

    async def interpret(self, *args):
        if self.interpret_error:
            raise self.interpret_error
        return await super().interpret(*args)

    async def write(self, *args, **context):
        if self.write_error:
            raise self.write_error
        return await super().write(*args, **context)


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (ProviderTimeout(), 504, "PROVIDER_TIMEOUT"),
        (RateLimited(), 429, "RATE_LIMITED"),
        (InvalidProviderResponse(), 502, "INVALID_PROVIDER_RESPONSE"),
        (ProviderUnavailable(), 503, "PROVIDER_UNAVAILABLE"),
    ],
)
def test_interpret_failures_keep_the_contract_codes(
    error: Exception, status: int, code: str
) -> None:
    series_provider = FakeSeriesProvider()
    client = make_client(
        series_provider, FailingConversationalProvider(interpret_error=error)
    )

    response = client.post("/api/recommendations", json={"message": "Misterio"})

    assert response.status_code == status
    assert response.json() == {
        "error": {"code": code, "message": error.user_message}
    }
    assert series_provider.criteria is None


@pytest.mark.parametrize(
    "error",
    [
        ProviderTimeout(),
        RateLimited(),
        InvalidProviderResponse(),
        ProviderUnavailable(),
        RuntimeError("secret internal detail"),
    ],
)
def test_write_failures_return_only_verified_candidates(error: Exception) -> None:
    verified = make_series("verified", "Serie temporal")
    series_provider = FakeSeriesProvider(
        discovered=[verified, make_series("old", "Antigua", year=2016)]
    )
    client = make_client(
        series_provider, FailingConversationalProvider(write_error=error)
    )

    response = client.post("/api/recommendations", json={"message": "Misterio"})

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"type", "message", "preferences", "recommendations"}
    assert payload["type"] == "recommendations"
    assert payload["message"]
    assert payload["preferences"]["genres"] == ["Misterio"]
    assert payload["recommendations"] == [
        {
            "series": verified.model_dump(by_alias=True, mode="json"),
            "reason": "Coincide en género: Misterio.",
        }
    ]
    assert "secret internal detail" not in response.text


def test_write_fallback_respects_the_recommendation_limit() -> None:
    series_provider = FakeSeriesProvider(
        discovered=[make_series(str(i), f"Serie {i}") for i in range(20)]
    )
    client = make_client(
        series_provider,
        FailingConversationalProvider(
            write_error=ProviderTimeout(),
            interpretation=Interpretation(
                intent="recommend", preferences=Preferences()
            ),
        ),
    )

    response = client.post("/api/recommendations", json={"message": "Populares"})

    reasons = [item["reason"] for item in response.json()["recommendations"]]
    assert reasons == [GENERIC_REASON] * 12


@pytest.mark.parametrize(
    "selected_ids", [[], ["invented"], ["invented", "also-invented"]]
)
def test_narrative_without_verified_series_uses_the_fallback(
    selected_ids: list[str],
) -> None:
    client = make_client(
        FakeSeriesProvider(discovered=[make_series("verified", "Serie")]),
        FakeConversationalProvider(
            narrative=Narrative(
                message="Texto del proveedor.",
                recommendations=[
                    NarrativeRecommendation(id=item, reason="Inventado.")
                    for item in selected_ids
                ],
            )
        ),
    )

    payload = client.post(
        "/api/recommendations", json={"message": "Misterio"}
    ).json()

    assert payload["type"] == "recommendations"
    assert payload["message"] == FALLBACK_MESSAGE
    assert [
        (item["series"]["id"], item["reason"])
        for item in payload["recommendations"]
    ] == [("verified", "Coincide en género: Misterio.")]


@pytest.mark.parametrize(
    ("reasons", "expected"),
    [
        (MatchReason((), ()), GENERIC_REASON),
        (
            MatchReason(("Drama", "Misterio"), ()),
            "Coincide en género: Drama, Misterio.",
        ),
        (MatchReason((), ("viajes", "time")), GENERIC_REASON),
        (MatchReason(("Drama",), ("viajes",)), "Coincide en género: Drama."),
    ],
)
def test_reason_states_only_what_matched(
    reasons: MatchReason, expected: str
) -> None:
    assert describe_match(reasons) == expected
