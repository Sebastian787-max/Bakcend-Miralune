"""Unexpected failures answer the generic envelope and leak nothing."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.services.dependencies import get_series_provider

SECRET = "secret internal detail"
ORIGIN = "http://localhost:5173"


class BrokenSeriesProvider:
    async def list_genre_options(self):
        raise RuntimeError(SECRET)


def test_unexpected_error_returns_internal_error_envelope(
    caplog: pytest.LogCaptureFixture,
) -> None:
    application = create_app(Settings(_env_file=None))
    application.dependency_overrides[get_series_provider] = BrokenSeriesProvider

    # raise_server_exceptions stays on: nothing may propagate to the server.
    with caplog.at_level(logging.ERROR), TestClient(application) as client:
        response = client.get("/api/genres", headers={"Origin": ORIGIN})

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "No se pudo completar la solicitud.",
        }
    }
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert "RuntimeError" in caplog.text
    assert SECRET not in caplog.text
    assert "Traceback" not in caplog.text
