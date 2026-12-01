"""FastAPI dependencies for provider adapters."""

from collections.abc import AsyncIterator

import httpx
from anthropic import AsyncAnthropic
from fastapi import Request

from app.core.errors import ProviderUnavailable
from app.core.settings import Settings
from app.integrations.claude_client import ClaudeClient
from app.integrations.tmdb_client import TmdbClient
from app.services.ports import ConversationalProvider


def get_app_settings(request: Request) -> Settings:
    """Return settings bound to this application instance."""
    return request.app.state.settings


async def get_series_provider(
    request: Request,
) -> AsyncIterator[TmdbClient]:
    """Create a request-scoped TMDB adapter and HTTP client."""
    async with httpx.AsyncClient() as http_client:
        yield TmdbClient(http_client, request.app.state.settings)


async def get_conversational_provider(
    request: Request,
) -> AsyncIterator[ConversationalProvider]:
    """Create a request-scoped Claude adapter."""
    settings: Settings = request.app.state.settings
    api_key = settings.anthropic_api_key
    if api_key is None:
        raise ProviderUnavailable()

    async with AsyncAnthropic(
        api_key=api_key.get_secret_value(),
    ) as client:
        yield ClaudeClient(client, settings)
