from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Miralune API"
    environment: str = "development"
    cors_origins: str = "http://localhost:5173"
    tmdb_read_token: SecretStr | None = None
    tmdb_timeout_seconds: float = Field(default=10.0, gt=0)
    tmdb_vote_count_gte: int = Field(default=10, ge=0)
    exclude_future_releases: bool = True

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
