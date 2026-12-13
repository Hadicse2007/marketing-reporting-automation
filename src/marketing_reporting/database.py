
from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_database_url() -> str:
    """Load and return the PostgreSQL connection URL."""

    env_file = PROJECT_ROOT / ".env"
    load_dotenv(env_file)

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. "
            "Add it to the project-root .env file."
        )

    return database_url


def get_connection() -> psycopg.Connection:
    """Create and return a PostgreSQL connection.

    Use the returned connection as a context manager
    to handle transaction commit, rollback and closure.
    """

    return psycopg.connect(get_database_url())
