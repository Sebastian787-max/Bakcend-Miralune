"""Provider messages about filters are replaced; other messages are kept."""

import pytest
from test_recommendations_api import (
    FakeConversationalProvider,
    FakeSeriesProvider,
    make_client,
    make_series,
)

from app.recommendations.exclusion_notice import SAFE_INTRODUCTION, safe_introduction
from app.schemas import (
    Interpretation,
    Narrative,
    NarrativeRecommendation,
    Preferences,
)

EXCLUDED = ("Comedia", "Action & Adventure", "terror")


@pytest.mark.parametrize(
    "text",
    [
        "No se aplicó ningún filtro de exclusión de género.",
        "He filtrado los resultados.",
        "Excluí lo que no querías.",
        "No se pudo aplicar tu petición.",
        "Series de misterio sin terror.",
        "Dramas sin comedias.",
        "Misterio sin animación ni TERROR.",
        "Algo sin escenas de acción.",
        # An applied genre, an unknown one, and different case or accents.
        "Todas son de misterio y ninguna es comedia.",
        "Ninguna es de terror.",
        "NINGUNA ES DE TÉRROR.",
        "Aquí no hay Comédias.",
        "Tampoco verás Action & Adventure.",
    ],
)
def test_filter_talk_is_replaced(text: str) -> None:
    assert safe_introduction(text, EXCLUDED) == SAFE_INTRODUCTION


@pytest.mark.parametrize(
    "text",
    [
        "Estas series combinan drama y misterio.",
        "Sin duda, hay buenas opciones de drama.",
        "Un pueblo sin salida.",
        # Excluded names inside other words are not mentions.
        "Una tragicomedia sobre un pueblo.",
        "Criaturas aterradoras y comediantes.",
    ],
)
def test_other_text_is_kept(text: str) -> None:
    assert safe_introduction(text, EXCLUDED) == text


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("Dramas para ti.", "Dramas para ti. Excluí: Comedia."),
        (
            "Dramas sin comedia; no se aplicó otro filtro.",
            f"{SAFE_INTRODUCTION} Excluí: Comedia.",
        ),
    ],
)
def test_endpoint_keeps_server_sentences_on_both_paths(
    written: str, expected: str
) -> None:
    conversational = FakeConversationalProvider(
        interpretation=Interpretation(
            intent="recommend",
            preferences=Preferences(excluded_genres=["Comedia"]),
        ),
        narrative=Narrative(
            message=written,
            recommendations=[NarrativeRecommendation(id="a", reason="Ok.")],
        ),
    )
    client = make_client(
        FakeSeriesProvider(discovered=[make_series("a", "A")]), conversational
    )

    response = client.post("/api/recommendations", json={"message": "Dramas"})

    assert response.json()["message"] == expected
