"""Written reasons must be grounded in the data that was provided."""

from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
    make_series,
)

from app.integrations.prompts import SYSTEM_PROMPT_WRITE
from app.schemas import Narrative, NarrativeRecommendation


def test_series_without_synopsis_gets_the_deterministic_reason() -> None:
    described = make_series("described", "A")
    bare = make_series("bare", "B").model_copy(update={"synopsis": None})
    narrative = Narrative(
        message="Opciones.",
        recommendations=[
            NarrativeRecommendation(id=item, reason="Texto de Claude.")
            for item in ("described", "bare")
        ],
    )
    client = make_client(
        FakeSeriesProvider(discovered=[described, bare]),
        FakeConversationalProvider(narrative=narrative),
    )

    payload = client.post("/api/recommendations", json={"message": "Misterio"})

    reasons = {
        item["series"]["id"]: item["reason"]
        for item in payload.json()["recommendations"]
    }
    assert reasons == {
        "described": "Texto de Claude.",
        "bare": "Coincide en género: Misterio.",
    }


def test_write_prompt_forbids_ungrounded_descriptions() -> None:
    prompt = " ".join(SYSTEM_PROMPT_WRITE.split())

    assert "PROHIBIDO describir tramas" in prompt
    assert "géneros, año, valoración y sinopsis" in prompt
