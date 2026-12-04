"""Shared provider adapters and the FastAPI dependencies that expose them."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from anthropic import AsyncAnthropic
from fastapi import FastAPI, Request

from app.core.errors import ProviderUnavailable
from app.core.settings import Settings
from app.integrations.claude_client import ClaudeClient
from app.integrations.tmdb_client import TmdbClient
from app.recommendations.ranking import RankedSeries
from app.schemas import Interpretation, Message, Narrative, Preferences, Series
from app.services.ports import ConversationalProvider, SeriesProvider


class UnconfiguredConversationalProvider:
    """Stand-in without an API key: it fails when used, not when injected.

    FastAPI resolves dependencies before reporting body errors, so raising during
    injection would answer 503 to a request that deserves a 422.
    """

    async def interpret(
        self,
        message: str,
        context: list[Message],
        previous_preferences: Preferences | None,
        allowed_genres: list[str],
        min_year: int,
        max_year: int,
    ) -> Interpretation:
        raise ProviderUnavailable()

    async def write(
        self,
        preferences: Preferences,
        ranked_candidates: list[RankedSeries],
        max_results: int,
        *,
        unapplied_exclusions: tuple[str, ...] = (),
        references: tuple[Series, ...] = (),
    ) -> Narrative:
        raise ProviderUnavailable()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Build one adapter per provider and close its connections on shutdown."""
    settings: Settings = application.state.settings
    async with httpx.AsyncClient() as http_client:
        application.state.series_provider = TmdbClient(http_client, settings)
        api_key = settings.anthropic_api_key
        if api_key is None:
            application.state.conversational_provider = (
                UnconfiguredConversationalProvider()
            )
            yield
            return

        async with AsyncAnthropic(api_key=api_key.get_secret_value()) as client:
            application.state.conversational_provider = ClaudeClient(client, settings)
            yield


def get_app_settings(request: Request) -> Settings:
    """Return settings bound to this application instance."""
    return request.app.state.settings


def get_series_provider(request: Request) -> SeriesProvider:
    """Return the shared TMDB adapter, so its caches outlive a request."""
    return request.app.state.series_provider


def get_conversational_provider(request: Request) -> ConversationalProvider:
    """Return the shared Claude adapter, or its unconfigured stand-in."""
    return request.app.state.conversational_provider
