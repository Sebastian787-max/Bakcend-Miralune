"""User preference exchange models."""

from typing import Self

from pydantic import Field, model_validator

from .base import ContractModel
from .limits import DESCRIPTION_MAX_LENGTH, GENRES_MAX_ITEMS


class Preferences(ContractModel):
    """Preferences used to filter and rank series."""

    genres: list[str] = Field(default_factory=list, max_length=GENRES_MAX_ITEMS)
    excluded_genres: list[str] = Field(
        default_factory=list,
        max_length=GENRES_MAX_ITEMS,
    )
    min_year: int | None = Field(default=None, strict=True)
    max_year: int | None = Field(default=None, strict=True)
    description: str | None = Field(
        default=None,
        max_length=DESCRIPTION_MAX_LENGTH,
    )

    @model_validator(mode="after")
    def validate_year_range(self) -> Self:
        if (
            self.min_year is not None
            and self.max_year is not None
            and self.min_year > self.max_year
        ):
            raise ValueError("minYear cannot be greater than maxYear")
        return self
