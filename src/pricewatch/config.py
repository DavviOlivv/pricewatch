"""Application configuration loaded via pydantic-settings."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Pricewatch API."""

    model_config = SettingsConfigDict(
        env_prefix="PRICEWATCH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Pricewatch API"
    app_version: str = "0.1.0"
    database_url: str = "sqlite:///./pricewatch.db"
    quote_api_base_url: str = "https://economia.awesomeapi.com.br/json/last"
    http_timeout_seconds: float = Field(default=10.0, gt=0)
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
