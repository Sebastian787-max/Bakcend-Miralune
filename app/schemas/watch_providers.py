"""Streaming availability response contract."""

from .base import ContractModel


class WatchProvider(ContractModel):
    """A streaming service and its optional TMDB logo."""

    name: str
    logo_url: str | None = None


class WatchProviders(ContractModel):
    """Streaming services where a series can be watched in one region."""

    region: str
    providers: list[WatchProvider]
    link: str | None = None


class WatchRegion(ContractModel):
    """A country supported by the streaming availability provider."""

    code: str
    name: str


class WatchRegionList(ContractModel):
    """Countries supported by the streaming availability provider."""

    regions: list[WatchRegion]
