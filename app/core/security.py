"""
app/core/security.py
────────────────────
Implements the API Key verification security layer.
Accepts API keys via the 'X-API-Key' header only.
"""

import logging
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader
from app.core.config import get_settings

logger = logging.getLogger("api_gateway")

# Header-only security scheme
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(
    api_key: str | None = Security(api_key_header)
) -> str:
    """
    Validates the client's API Key against the configured settings.
    - Missing key -> HTTP 401 Unauthorized
    - Invalid key -> HTTP 403 Forbidden
    """
    settings = get_settings()

    if not api_key:
        logger.warning("API Authentication failed: X-API-Key header is missing.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: API Key is missing. Please provide X-API-Key in headers.",
        )

    if api_key != settings.api_key:
        logger.warning("API Authentication failed: Invalid API Key provided.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Invalid API Key.",
        )

    return api_key
