"""
app/core/logging.py
───────────────────
Configures structured console and rotating file logging for the application.
"""

import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from app.core.config import get_settings


def setup_logging():
    """
    Sets up structured logging with stdout stream and RotatingFileHandler.
    Configures levels and logs formatting.
    """
    settings = get_settings()
    logger = logging.getLogger("api_gateway")

    # Determine log level
    level_name = settings.log_level.upper()
    log_level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(log_level)

    # Avoid duplicate handlers if setup is called multiple times
    if not logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] in %(module)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 1. Console stream handler (stdout)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # 2. Rotating file handler (if log file path is configured)
        file_handler = None
        if settings.log_file:
            log_dir = os.path.dirname(settings.log_file)
            if log_dir:
                os.makedirs(log_dir, exist_ok=True)

            # Rotate when log file reaches 5MB, keeping up to 5 backups
            file_handler = RotatingFileHandler(
                settings.log_file,
                maxBytes=5 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        # Configure root logger to output warnings/errors from dependencies
        root_logger = logging.getLogger()
        if not root_logger.handlers:
            root_logger.addHandler(console_handler)
            if file_handler is not None:
                root_logger.addHandler(file_handler)
            root_logger.setLevel(logging.WARNING)

    return logger
