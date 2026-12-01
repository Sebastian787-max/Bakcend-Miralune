"""Temporary recommendation request route for contract validation."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.clock import Clock, get_clock
from app.recommendations.year_range import allowed_year_range
from app.schemas import (
    ErrorDetail,
    ErrorResponse,
    RecommendationRequest,
)

router = APIRouter(prefix="/api")


@router.post("/recommendations", status_code=501)
async def validate_recommendation_request(
    recommendation_request: RecommendationRequest,
    clock: Clock = Depends(get_clock),
) -> JSONResponse:
    """Validate a request and defer implementation to T14."""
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
        response = ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message=(
                    f"El año debe estar entre {minimum_year} y {maximum_year}"
                ),
            )
        )
        return JSONResponse(
            status_code=422,
            content=response.model_dump(by_alias=True),
        )

    response = ErrorResponse(
        error=ErrorDetail(
            code="NOT_IMPLEMENTED",
            message="La generación de recomendaciones aún no está disponible.",
        )
    )
    return JSONResponse(
        status_code=501,
        content=response.model_dump(by_alias=True),
    )
