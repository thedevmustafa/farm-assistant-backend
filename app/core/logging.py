"""
app/core/logging.py
───────────────────
Configures the logging system for the unified API Gateway.
Produces structured, clean logs for requests, execution times, warnings, and errors.
"""

import logging
import sys


def setup_logging():
    """
    Sets up basic configuration for Python logging.
    Logs to stdout with a clean, readable format.
    """
    logger = logging.getLogger("api_gateway")
    logger.setLevel(logging.INFO)
    
    # Avoid duplicate handlers if setup is called multiple times
    if not logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] in %(module)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Configure root logger as well to catch other logs
        root_logger = logging.getLogger()
        if not root_logger.handlers:
            root_logger.addHandler(handler)
            root_logger.setLevel(logging.WARNING)

    return logger
