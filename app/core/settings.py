from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Miralune API"
    environment: str = "development"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174"
    )
    tmdb_read_token: SecretStr | None = None
    tmdb_timeout_seconds: float = Field(default=10.0, gt=0)
    tmdb_vote_count_gte: int = Field(default=10, ge=0)
    exclude_future_releases: bool = True
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-haiku-5-5"
    anthropic_timeout: float = Field(default=30.0, gt=0)
    anthropic_max_tokens: int = Field(default=2048, gt=0)
    anthropic_temperature: float = Field(
        default=0.1,
        ge=0.0,
        le=1.0,
    )
    context_max_messages: int = Field(default=10, ge=0)

    @field_validator("tmdb_read_token", "anthropic_api_key", mode="before")
    @classmethod
    def blank_secret_is_missing(cls, value: object) -> object:
        """Treat an empty variable, as in `.env.example`, as not configured."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
