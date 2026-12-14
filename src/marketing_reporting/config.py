
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_ENVIRONMENTS = {
    "development",
    "testing",
    "production",
}

ALLOWED_LOG_LEVELS = {
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
}


@dataclass(frozen=True, slots=True)
class Settings:
    """Application configuration."""

    database_url: str
    app_env: str
    log_level: str
    log_file: Path


def get_settings() -> Settings:
    """Load and validate application settings."""

    load_dotenv(PROJECT_ROOT / ".env")

    database_url = os.getenv("DATABASE_URL", "").strip()

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. "
            "Add it to the project-root .env file."
        )

    app_env = (
        os.getenv("APP_ENV", "development").strip().lower()
        or "development"
    )

    if app_env not in ALLOWED_ENVIRONMENTS:
        raise RuntimeError(
            f"Invalid APP_ENV: {app_env}. "
            f"Allowed values: {', '.join(sorted(ALLOWED_ENVIRONMENTS))}"
        )

    log_level = (
        os.getenv("LOG_LEVEL", "INFO").strip().upper()
        or "INFO"
    )

    if log_level not in ALLOWED_LOG_LEVELS:
        raise RuntimeError(
            f"Invalid LOG_LEVEL: {log_level}. "
            f"Allowed values: {', '.join(sorted(ALLOWED_LOG_LEVELS))}"
        )

    log_file_value = (
        os.getenv(
            "LOG_FILE",
            "logs/marketing_reporting.log",
        ).strip()
        or "logs/marketing_reporting.log"
    )

    log_file = Path(log_file_value).expanduser()

    if not log_file.is_absolute():
        log_file = PROJECT_ROOT / log_file

    return Settings(
        database_url=database_url,
        app_env=app_env,
        log_level=log_level,
        log_file=log_file.resolve(),
    )
