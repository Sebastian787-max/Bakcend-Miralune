from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.catalog import router as catalog_router
from app.api.exception_handlers import (
    http_exception_handler,
    internal_error_middleware,
    provider_exception_handler,
    request_validation_exception_handler,
)
from app.api.health import router as health_router
from app.api.recommendations import router as recommendations_router
from app.core.clock import Clock, get_clock
from app.core.errors import ProviderError
from app.core.settings import Settings, get_settings
from app.services.dependencies import lifespan


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    application_settings = settings or get_settings()
    application = FastAPI(title=application_settings.app_name, lifespan=lifespan)
    application.state.settings = application_settings
    # Registered before CORS so that CORS wraps it and 500s keep their headers.
    application.middleware("http")(internal_error_middleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=application_settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    application.add_exception_handler(
        RequestValidationError,
        request_validation_exception_handler,
    )
    application.add_exception_handler(ProviderError, provider_exception_handler)
    application.add_exception_handler(
        HTTPException,
        http_exception_handler,
    )
    application.include_router(health_router)
    application.include_router(recommendations_router)
    application.include_router(catalog_router)
    if clock is not None:
        application.dependency_overrides[get_clock] = lambda: clock
    return application


app = create_app()
