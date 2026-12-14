
import pytest

from marketing_reporting import config


def test_get_settings_reads_environment_variables(
    monkeypatch,
) -> None:
    expected_url = (
        "postgresql://postgres:test@localhost:5432/marketing_reporting_db"
    )

    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )

    monkeypatch.setenv("DATABASE_URL", expected_url)
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("LOG_FILE", "tmp/test.log")

    settings = config.get_settings()

    assert settings.database_url == expected_url
    assert settings.app_env == "testing"
    assert settings.log_level == "DEBUG"
    assert settings.log_file == (
        config.PROJECT_ROOT / "tmp" / "test.log"
    ).resolve()


def test_get_settings_uses_default_values(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://localhost/marketing_reporting_db",
    )

    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.delenv("LOG_FILE", raising=False)

    settings = config.get_settings()

    assert settings.app_env == "development"
    assert settings.log_level == "INFO"
    assert settings.log_file == (
        config.PROJECT_ROOT
        / "logs"
        / "marketing_reporting.log"
    ).resolve()


def test_get_settings_rejects_missing_database_url(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )

    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(
        RuntimeError,
        match="DATABASE_URL is not configured",
    ):
        config.get_settings()


def test_get_settings_rejects_invalid_log_level(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://localhost/marketing_reporting_db",
    )
    monkeypatch.setenv("LOG_LEVEL", "INVALID")

    with pytest.raises(
        RuntimeError,
        match="Invalid LOG_LEVEL",
    ):
        config.get_settings()


def test_get_settings_rejects_invalid_environment(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://localhost/marketing_reporting_db",
    )
    monkeypatch.setenv("APP_ENV", "invalid")

    with pytest.raises(
        RuntimeError,
        match="Invalid APP_ENV",
    ):
        config.get_settings()
