"""Deterministic narrative used when the conversational provider cannot write."""

from collections.abc import Sequence

from app.schemas import Recommendation

from .ranking import MatchReason, RankedSeries

FALLBACK_MESSAGE = "Encontré estas series verificadas según tu búsqueda."
GENERIC_REASON = "Serie verificada que cumple los filtros de tu búsqueda."


def build_fallback_recommendations(
    ranked_candidates: Sequence[RankedSeries],
) -> list[Recommendation]:
    """Explain each verified candidate using only its genre matches."""
    return [
        Recommendation(series=item.series, reason=describe_match(item.reasons))
        for item in ranked_candidates
    ]


def describe_match(reasons: MatchReason) -> str:
    """Cite matched genres only: matched words are unaccented ranking tokens."""
    if reasons.genres:
        return f"Coincide en género: {', '.join(reasons.genres)}."
    return GENERIC_REASON
