"""Catalog response contracts."""

from .base import ContractModel
from .series import Series


class Genre(ContractModel):
    """A provider genre exposed to the frontend."""

    id: int
    name: str


class GenreList(ContractModel):
    """Available genres."""

    genres: list[Genre]


class SeriesList(ContractModel):
    """A bounded list of verified series."""

    results: list[Series]
