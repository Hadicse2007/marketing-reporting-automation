
from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_TEST_DATABASE = "marketing_reporting_test_db"

REQUIRED_TABLES = (
    "campaign_import_batches",
    "campaign_records",
    "campaign_import_rejections",
)


@pytest.fixture
def db_connection():
    """Provide an isolated PostgreSQL transaction for each test."""

    load_dotenv(PROJECT_ROOT / ".env")

    test_database_url = os.getenv("TEST_DATABASE_URL")

    if not test_database_url:
        pytest.fail(
            "TEST_DATABASE_URL is missing from the project .env file."
        )

    config = conninfo_to_dict(test_database_url)

    if config.get("dbname") != EXPECTED_TEST_DATABASE:
        pytest.fail(
            "Integration tests must use "
            f"{EXPECTED_TEST_DATABASE!r}. "
            "Development databases are not allowed."
        )

    conn = psycopg.connect(test_database_url)

    try:
        actual_database = conn.execute(
            "SELECT current_database()"
        ).fetchone()[0]

        if actual_database != EXPECTED_TEST_DATABASE:
            pytest.fail(
                f"Connected to unexpected database: {actual_database}"
            )

        existing_tables = {
            row[0]
            for row in conn.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = ANY(%s)
                """,
                (list(REQUIRED_TABLES),),
            ).fetchall()
        }

        missing_tables = set(REQUIRED_TABLES) - existing_tables

        if missing_tables:
            pytest.fail(
                "Required database tables are missing: "
                + ", ".join(sorted(missing_tables))
            )

        yield conn

    finally:
        conn.rollback()
        conn.close()
