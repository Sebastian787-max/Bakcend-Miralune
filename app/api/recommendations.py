"""Conversational series recommendation endpoint."""

import logging
from dataclasses import replace
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.clock import Clock, get_clock
from app.core.settings import Settings
from app.recommendations.date_window import build_date_window
from app.recommendations.exclusion_notice import (
    exclusion_sentences,
    safe_introduction,
)
from app.recommendations.fallback import (
    FALLBACK_MESSAGE,
    build_fallback_recommendations,
    describe_match,
)
from app.recommendations.genre_translation import translate_user_genres
from app.recommendations.normalization import normalize_genres, normalize_text
from app.recommendations.preference_merge import merge_preferences
from app.recommendations.ranking import RankedSeries
from app.recommendations.selection import select_recommendations
from app.recommendations.year_range import allowed_year_range
from app.schemas import (
    Interpretation,
    Recommendation,
    RecommendationRequest,
    RecommendationResponse,
    Series,
)
from app.schemas.limits import RECOMMENDATIONS_MAX_ITEMS
from app.schemas.recommendations import RecommendationResponseType
from app.services.dependencies import (
    get_app_settings,
    get_conversational_provider,
    get_series_provider,
)
from app.services.ports import ConversationalProvider, DiscoverCriteria, SeriesProvider

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def validate_recommendation_request(
    recommendation_request: RecommendationRequest,
    clock: Clock = Depends(get_clock),
) -> RecommendationRequest:
    """Reject explicit years outside the supported range before provider calls."""
    preferences = recommendation_request.preferences
    minimum_year, maximum_year = allowed_year_range(clock.today())
    selected_years = (
        []
        if preferences is None
        else [
            year
            for year in (preferences.min_year, preferences.max_year)
            if year is not None
        ]
    )
    if any(year < minimum_year or year > maximum_year for year in selected_years):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "YEAR_RANGE",
                "minimum": minimum_year,
                "maximum": maximum_year,
            },
        )
    return recommendation_request


@router.post(
    "/recommendations",
    response_model=RecommendationResponse,
)
async def generate_recommendations(
    recommendation_request: Annotated[
        RecommendationRequest,
        Depends(validate_recommendation_request),
    ],
    series_provider: Annotated[
        SeriesProvider,
        Depends(get_series_provider),
    ],
    conversational_provider: Annotated[
        ConversationalProvider,
        Depends(get_conversational_provider),
    ],
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> RecommendationResponse:
    """Interpret a request, find verified candidates, and explain matches."""
    minimum_year, maximum_year = allowed_year_range(clock.today())
    available_genres = await series_provider.list_genres()
    interpretation = await conversational_provider.interpret(
        recommendation_request.message,
        recommendation_request.context or [],
        recommendation_request.preferences,
        available_genres,
        minimum_year,
        maximum_year,
    )

    if interpretation.intent == "out_of_scope":
        return _empty_response(
            "out_of_scope",
            "Miralune recomienda series de televisión estrenadas desde 2017.",
            interpretation,
        )
    if interpretation.intent == "clarify":
        return _empty_response(
            "clarification",
            interpretation.clarification_question
            or "¿Qué tipo de serie te gustaría ver?",
            interpretation,
        )

    preferences, requested_themes = merge_preferences(
        recommendation_request.preferences,
        interpretation.preferences,
        available_genres,
    )
    interpretation = interpretation.model_copy(
        update={
            "preferences": preferences,
            "themes": list(
                dict.fromkeys([*interpretation.themes, *requested_themes])
            )[:5],
        }
    )
    unapplied = _unapplied_exclusions(
        recommendation_request, interpretation, available_genres
    )
    references = await _find_references(series_provider, interpretation.similar_to)
    ranked_candidates = await _find_candidates(
        series_provider, interpretation, references, clock.today(), settings
    )
    if not ranked_candidates:
        return _with_notice(
            _empty_response(
                "no_results",
                "No encontré coincidencias verificadas. Puedes ajustar tu consulta.",
                interpretation,
            ),
            unapplied,
        )

    try:
        narrative = await conversational_provider.write(
            interpretation.preferences,
            ranked_candidates,
            RECOMMENDATIONS_MAX_ITEMS,
            unapplied_exclusions=unapplied,
            references=tuple(references),
        )
    except Exception as error:
        # The candidates are already verified, so a failed narrative must not
        # discard them. Only the error type is logged: details may be sensitive.
        logger.warning("Narrative fallback after %s", type(error).__name__)
        return _with_notice(
            _fallback_response(ranked_candidates, interpretation), unapplied
        )

    series_by_id = {item.series.id: item.series for item in ranked_candidates}
    reasons_by_id: dict[str, str] = {}
    for item in narrative.recommendations:
        if item.id in series_by_id:
            reasons_by_id.setdefault(item.id, item.reason)
    recommendations = [
        Recommendation(
            series=candidate.series,
            # Without a synopsis there is nothing to ground a written reason on.
            reason=(
                reasons_by_id[candidate.series.id]
                if candidate.series.synopsis
                else describe_match(candidate.reasons)
            ),
        )
        for candidate in ranked_candidates
        if candidate.series.id in reasons_by_id
    ]
    if not recommendations:
        logger.warning("Narrative fallback: no verified series selected")
        return _with_notice(
            _fallback_response(ranked_candidates, interpretation), unapplied
        )
    return _with_notice(
        RecommendationResponse(
            type="recommendations",
            message=safe_introduction(
                narrative.message,
                (*interpretation.preferences.excluded_genres, *unapplied),
            ),
            preferences=interpretation.preferences,
            recommendations=recommendations,
        ),
        unapplied,
    )


def _unapplied_exclusions(
    request: RecommendationRequest,
    interpretation: Interpretation,
    available_genres: list[str],
) -> tuple[str, ...]:
    """Collect excluded genres, from either source, that TMDB does not have."""
    requested = request.preferences.excluded_genres if request.preferences else []
    _, unknown = translate_user_genres(requested, available_genres)
    unique: dict[str, str] = {}
    for value in (*interpretation.ignored_exclusions, *unknown):
        unique.setdefault(value.casefold(), value)
    return tuple(unique.values())


def _with_notice(
    response: RecommendationResponse,
    unapplied: tuple[str, ...],
) -> RecommendationResponse:
    """End the message with the server's own account of the exclusions."""
    sentences = exclusion_sentences(response.preferences.excluded_genres, unapplied)
    if not sentences:
        return response
    return response.model_copy(update={"message": f"{response.message} {sentences}"})


async def _find_candidates(
    series_provider: SeriesProvider,
    interpretation: Interpretation,
    references: list[Series],
    today: date,
    settings: Settings,
) -> list[RankedSeries]:
    """Search for every genre first, widening to any genre if results are short.

    Reference titles only identify a series whose genres drive the search; the
    title search results are never candidates themselves. At most two discovery
    queries are made per request.
    """
    preferences = interpretation.preferences
    date_from, date_to = build_date_window(
        preferences.min_year,
        preferences.max_year,
        today,
        settings.exclude_future_releases,
    )
    excluded = normalize_genres(preferences.excluded_genres)
    reference_genres = tuple(
        dict.fromkeys(
            genre
            for reference in references
            for genre in reference.genres
            if not normalize_genres([genre]) & excluded
        )
    )
    # Without a usable reference, the preferred genres drive the search.
    search_genres = reference_genres or tuple(preferences.genres)
    criteria = DiscoverCriteria(
        genres=search_genres,
        excluded_genres=tuple(preferences.excluded_genres),
        themes=tuple(interpretation.themes),
        date_from=date_from,
        date_to=date_to,
    )
    candidates = list((await series_provider.discover(criteria)).series)

    reference_ids = {reference.id for reference in references}
    reference_titles = {normalize_text(title) for title in interpretation.similar_to}

    def select(found: list[Series]) -> list[RankedSeries]:
        return select_recommendations(
            [
                series
                for series in found
                if series.id not in reference_ids
                and normalize_text(series.title) not in reference_titles
                and normalize_text(series.original_title or "") not in reference_titles
            ],
            preferences,
            today,
            settings.exclude_future_releases,
            RECOMMENDATIONS_MAX_ITEMS,
            themes=tuple(interpretation.themes),
            diversify=not preferences.genres
            and not interpretation.themes
            and not interpretation.similar_to,
        )

    ranked = select(candidates)
    # With a single genre, "any" and "every" are the same query.
    if len(search_genres) > 1 and len(ranked) < RECOMMENDATIONS_MAX_ITEMS:
        wider = await series_provider.discover(
            replace(criteria, match_any_genre=True)
        )
        ranked = select([*candidates, *wider.series])
    return ranked


async def _find_references(
    series_provider: SeriesProvider,
    titles: list[str],
) -> list[Series]:
    """Pick the best match per title: an exact name, else the top result."""
    references: list[Series] = []
    for title in titles:
        found = await series_provider.search_title(title)
        if not found:
            continue
        wanted = normalize_text(title)
        references.append(
            next(
                (
                    series
                    for series in found
                    if wanted
                    in (
                        normalize_text(series.title),
                        normalize_text(series.original_title or ""),
                    )
                ),
                found[0],
            )
        )
    return references


def _fallback_response(
    ranked_candidates: list[RankedSeries],
    interpretation: Interpretation,
) -> RecommendationResponse:
    return RecommendationResponse(
        type="recommendations",
        message=FALLBACK_MESSAGE,
        preferences=interpretation.preferences,
        recommendations=build_fallback_recommendations(ranked_candidates),
    )


def _empty_response(
    response_type: RecommendationResponseType,
    message: str,
    interpretation: Interpretation,
) -> RecommendationResponse:
    return RecommendationResponse(
        type=response_type,
        message=message,
        preferences=interpretation.preferences,
        recommendations=[],
    )
