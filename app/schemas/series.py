"""Series exchange models."""

from datetime import date

from pydantic import Field

from .base import ContractModel
from .limits import GENRES_MAX_ITEMS


class Series(ContractModel):
    """Verifiable metadata returned for a series."""

    id: str
    source: str
    title: str
    original_title: str | None = None
    first_air_date: date
    genres: list[str] = Field(max_length=GENRES_MAX_ITEMS)
    synopsis: str | None = None
    poster_url: str | None = None
    rating: float | None = None
    source_url: str | None = None
