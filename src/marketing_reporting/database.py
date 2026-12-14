
from __future__ import annotations

import psycopg
from psycopg import Connection

from .config import get_settings


def get_database_url() -> str:
    """Return the configured PostgreSQL connection URL."""

    return get_settings().database_url


def get_connection() -> Connection:
    """Create and return a PostgreSQL connection.

    Use the returned connection as a context manager
    to handle transaction commit, rollback and closure.
    """

    return psycopg.connect(get_database_url())
