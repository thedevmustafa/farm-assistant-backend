"""
app/core/dependencies.py
────────────────────────
Shared dependency injections used across the Gateway and feature routers.
"""

from app.core.security import verify_api_key

# Expose verify_api_key as a standard dependency
__all__ = ["verify_api_key"]
