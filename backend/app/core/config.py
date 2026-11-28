"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime settings for the EXPERA backend."""

    app_name: str = "EXPERA"
    environment: str = "development"
    database_path: str = str(BACKEND_DIR / "data" / "expera.db")
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Flagsmith Management API (backend-only)
    flagsmith_api_key: SecretStr | None = None
    flagsmith_api_base_url: str = "https://api.flagsmith.com/api/v1/"

    # Flagsmith Edge API (read-only SDK-visible evaluation)
    flagsmith_environment_key: SecretStr | None = None
    flagsmith_edge_base_url: str = "https://edge.api.flagsmith.com/api/v1/"

    # Explicit allowed Flagsmith project (int) and environment (str) boundaries
    flagsmith_project_id: int | None = None
    flagsmith_environment_id: str | None = None
    flagsmith_timeout_seconds: float = 10.0

    @field_validator("flagsmith_project_id", "flagsmith_environment_id", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        """Treat empty string env values as None and strip string identifiers."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def has_management_credentials(self) -> bool:
        """Return True if a non-empty Management API token is configured."""
        return bool(
            self.flagsmith_api_key
            and self.flagsmith_api_key.get_secret_value().strip()
        )

    @property
    def has_edge_credentials(self) -> bool:
        """Return True if a non-empty Edge environment key is configured."""
        return bool(
            self.flagsmith_environment_key
            and self.flagsmith_environment_key.get_secret_value().strip()
        )

    @property
    def has_boundary_config(self) -> bool:
        """Return True if both allowed project and allowed environment IDs are set."""
        return (
            self.flagsmith_project_id is not None
            and self.flagsmith_environment_id is not None
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
