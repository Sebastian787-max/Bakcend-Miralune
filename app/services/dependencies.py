"""FastAPI dependencies for provider adapters."""

from collections.abc import AsyncIterator

import httpx
from fastapi import Request

from app.core.settings import Settings
from app.integrations.tmdb_client import TmdbClient


def get_app_settings(request: Request) -> Settings:
    """Return settings bound to this application instance."""
    return request.app.state.settings


async def get_series_provider(
    request: Request,
) -> AsyncIterator[TmdbClient]:
    """Create a request-scoped TMDB adapter and HTTP client."""
    async with httpx.AsyncClient() as http_client:
        yield TmdbClient(http_client, request.app.state.settings)
