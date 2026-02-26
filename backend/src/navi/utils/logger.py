"""Logging setup for Navi."""
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


def setup_logger(
    name: str,
    level: str = "INFO",
    log_file_path: Optional[str] = None
) -> logging.Logger:
    """
    Set up a logger with the specified name and level.
    This configures the root logger so all child loggers inherit the configuration.

    Args:
        name: Logger name (should be the base package name like "navi")
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file_path: Optional path to log file. Supports {timestamp} placeholder.

    Returns:
        Configured logger instance
    """
    # Get the logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper()))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (if path provided)
    if log_file_path:
        # Replace {timestamp} placeholder
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        resolved_path = log_file_path.replace("{timestamp}", timestamp)

        # Ensure directory exists
        log_path = Path(resolved_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(getattr(logging, level.upper()))
        file_handler.setFormatter(JsonFormatter())
        logger.addHandler(file_handler)

    # Silence noisy third-party libraries
    logging.getLogger("google").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger by name.
    Child loggers will automatically inherit configuration from the parent logger.

    Args:
        name: Logger name (typically __name__ from the calling module)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)
