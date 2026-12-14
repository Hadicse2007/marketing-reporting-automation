
import pytest

from marketing_reporting import config, database


def test_get_database_url_reads_environment_variable(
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

    assert database.get_database_url() == expected_url


def test_get_database_url_raises_when_missing(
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
        database.get_database_url()


def test_get_connection_uses_database_url(
    monkeypatch,
) -> None:
    expected_url = (
        "postgresql://postgres:test@localhost:5432/marketing_reporting_db"
    )

    fake_connection = object()
    received_urls = []

    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda path: None,
    )
    monkeypatch.setenv("DATABASE_URL", expected_url)

    def fake_connect(url):
        received_urls.append(url)
        return fake_connection

    monkeypatch.setattr(
        database.psycopg,
        "connect",
        fake_connect,
    )

    result = database.get_connection()

    assert result is fake_connection
    assert received_urls == [expected_url]
