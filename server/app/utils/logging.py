"""
Secure Logging
==============
Structured logging with PII redaction.
Logger namespace is configurable via application_variables/app_identity.py.
"""

import logging
import re
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Optional

from app.config import get_settings
from application_variables.app_identity import LOG_NAMESPACE

settings = get_settings()

# ── PII Patterns to Redact ───────────────────────────────────────────
_PII_PATTERNS = [
    (re.compile(r'"password"\s*:\s*"[^"]*"', re.IGNORECASE), '"password": "[REDACTED]"'),
    (re.compile(r'"token"\s*:\s*"[^"]*"', re.IGNORECASE), '"token": "[REDACTED]"'),
    (re.compile(r'"secret"\s*:\s*"[^"]*"', re.IGNORECASE), '"secret": "[REDACTED]"'),
    (re.compile(r'"authorization"\s*:\s*"[^"]*"', re.IGNORECASE), '"authorization": "[REDACTED]"'),
    (re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE), 'Bearer [REDACTED]'),
]


class PIIRedactingFormatter(logging.Formatter):
    """Log formatter that automatically redacts sensitive data."""

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        for pattern, replacement in _PII_PATTERNS:
            message = pattern.sub(replacement, message)
        return message


def setup_logging(log_level: Optional[str] = None) -> logging.Logger:
    """
    Configure application logging with:
    - Console output (stderr)
    - Rotating file output (10MB per file, keep 5 backups)
    - PII redaction on all handlers
    """
    level = getattr(logging, (log_level or settings.LOG_LEVEL).upper(), logging.INFO)

    logger = logging.getLogger(LOG_NAMESPACE)
    logger.setLevel(level)
    logger.handlers.clear()

    fmt = PIIRedactingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    # File handler
    if settings.LOG_FILE:
        log_path = Path(settings.LOG_FILE)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "") -> logging.Logger:
    """Get a named child logger under the app namespace."""
    if name:
        return logging.getLogger(f"{LOG_NAMESPACE}.{name}")
    return logging.getLogger(LOG_NAMESPACE)
