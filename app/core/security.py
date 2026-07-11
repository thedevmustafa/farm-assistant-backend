"""
app/core/security.py
────────────────────
Implements the API Key verification security layer.
Accepts API keys via the 'X-API-Key' header.
Returns 401 Unauthorized for missing keys and 403 Forbidden for incorrect keys.
"""

from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader

from app.core.config import get_settings

# Declare the security scheme for Swagger UI
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(
    api_key: str | None = Security(api_key_header)
) -> str:
    """
    Validates the client's API Key against the configured settings.
    - Missing key -> HTTP 401
    - Invalid key -> HTTP 403
    """
    settings = get_settings()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: API Key is missing. Please provide X-API-Key in headers.",
        )
        
    if api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Invalid API Key.",
        )
        
    return api_key
