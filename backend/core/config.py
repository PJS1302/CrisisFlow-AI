"""Application configuration.

All runtime configuration is read from environment variables (optionally via
a `.env` file at the repository root) using pydantic-settings. No secrets are
hardcoded. See `.env.example` for the full list.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings (12-factor style)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "CrisisFlow AI"
    app_version: str = "0.1.0"
    environment: str = "development"  # development | test | production
    debug: bool = True
    log_level: str = "INFO"

    # --- Storage ---
    # Default is zero-setup SQLite for local dev; Docker Compose injects a
    # PostgreSQL URL. Any SQLAlchemy URL works (documented decision ADR-001).
    database_url: str = "sqlite:///./crisisflow.db"
    redis_url: str = "redis://localhost:6379/0"

    # --- API ---
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173"

    # --- Simulation (Phase 3+) ---
    simulation_tick_seconds: float = 5.0
    simulation_speed_multiplier: float = 1.0

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse the comma-separated CORS_ORIGINS env var into a list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor (import-safe singleton)."""
    return Settings()
