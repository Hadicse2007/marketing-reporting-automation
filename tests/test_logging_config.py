
import logging

from marketing_reporting.config import Settings
from marketing_reporting.logging_config import configure_logging


def create_settings(tmp_path, log_level="INFO"):
    return Settings(
        database_url="postgresql://localhost/test",
        app_env="testing",
        log_level=log_level,
        log_file=tmp_path / "logs" / "test.log",
    )


def test_configures_console_and_file_logging(
    tmp_path,
    capsys,
) -> None:
    settings = create_settings(tmp_path)

    logger = configure_logging(settings)

    logger.info("Reporting pipeline started.")

    captured = capsys.readouterr()

    assert "Reporting pipeline started." in captured.err

    assert settings.log_file.exists()

    assert "Reporting pipeline started." in (
        settings.log_file.read_text(encoding="utf-8")
    )


def test_redacts_sensitive_information(
    tmp_path,
) -> None:
    settings = create_settings(tmp_path)

    logger = configure_logging(settings)

    logger.error(
        "Connection failed: postgresql://admin:secret123@localhost/db"
    )

    logger.error("password=secret123")

    log_content = settings.log_file.read_text(
        encoding="utf-8"
    )

    assert "secret123" not in log_content
    assert "[REDACTED]" in log_content


def test_prevents_duplicate_handlers(
    tmp_path,
) -> None:
    settings = create_settings(tmp_path)

    logger = configure_logging(settings)

    configure_logging(settings)

    assert len(logger.handlers) == 2


def test_configures_debug_level(
    tmp_path,
) -> None:
    settings = create_settings(
        tmp_path,
        log_level="DEBUG",
    )

    logger = configure_logging(settings)

    assert logger.level == logging.DEBUG
