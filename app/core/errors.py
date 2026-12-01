"""Safe application errors raised by external providers."""


class ProviderError(Exception):
    """Base provider error with a user-safe message."""

    user_message = "El proveedor de series no está disponible temporalmente."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.user_message)


class ProviderUnavailable(ProviderError):
    """The provider could not complete the request."""


class ProviderTimeout(ProviderError):
    """The provider did not answer within the configured timeout."""

    user_message = "El proveedor de series tardó demasiado en responder."


class RateLimited(ProviderError):
    """The provider rejected the request because of its rate limit."""

    user_message = "Se alcanzó temporalmente el límite de consultas."


class InvalidProviderResponse(ProviderError):
    """The provider returned an invalid response structure."""

    user_message = "El proveedor devolvió una respuesta no válida."


class SeriesNotFound(ProviderError):
    """The requested series does not exist."""

    user_message = "No se encontró la serie solicitada."
