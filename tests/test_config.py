"""Phase 1 gate: configuration loading behaves correctly."""

from backend.core.config import Settings, get_settings


def test_settings_defaults_load() -> None:
    settings = get_settings()
    assert settings.app_name == "CrisisFlow AI"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.simulation_tick_seconds > 0


def test_cors_parsing() -> None:
    settings = Settings(cors_origins="http://a:1, http://b:2,")
    assert settings.cors_origins_list == ["http://a:1", "http://b:2"]


def test_sqlite_detection() -> None:
    assert Settings(database_url="sqlite:///./x.db").is_sqlite is True
    assert (
        Settings(database_url="postgresql+psycopg://u:p@localhost:5432/db").is_sqlite
        is False
    )
