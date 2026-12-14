
from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler

from .config import Settings, get_settings


class SecretRedactionFilter(logging.Filter):
    """Redact common credentials from log messages."""

    PATTERNS = (
        re.compile(
            r"(?i)(postgres(?:ql)?://[^:\s/@]+:)[^@\s]+(@)"
        ),
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token)"
            r"(\s*[=:]\s*)[^\s,;]+"
        ),
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()

        for pattern in self.PATTERNS:
            if pattern.groups == 2 and "://" in pattern.pattern:
                message = pattern.sub(
                    r"\1[REDACTED]\2",
                    message,
                )
            else:
                message = pattern.sub(
                    r"\1\2[REDACTED]",
                    message,
                )

        record.msg = message
        record.args = ()

        return True


def configure_logging(
    settings: Settings | None = None,
) -> logging.Logger:
    """Configure application console and rotating file logging."""

    settings = settings or get_settings()

    level = getattr(logging, settings.log_level.upper(), None)

    if not isinstance(level, int):
        raise ValueError(
            f"Invalid logging level: {settings.log_level}"
        )

    settings.log_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger = logging.getLogger("marketing_reporting")

    logger.setLevel(level)
    logger.propagate = False

    # Prevent duplicate handlers when configuration is repeated.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    redaction_filter = SecretRedactionFilter()

    console_handler = logging.StreamHandler()

    file_handler = RotatingFileHandler(
        settings.log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )

    for handler in (console_handler, file_handler):
        handler.setLevel(level)
        handler.setFormatter(formatter)
        handler.addFilter(redaction_filter)
        logger.addHandler(handler)

    return logger
