"""
app/core/exceptions.py
──────────────────────
Centralised exception handling for the FastAPI application.
Guarantees consistent JSON response format for all errors:
{
  "success": false,
  "message": "...",
  "errors": {...}
}
"""

import logging
from typing import Any
from fastapi import Request, status
from fastapi.responses import JSONResponse
from app.core.config import get_settings

logger = logging.getLogger("api_gateway")


async def http_exception_handler(request: Request, exc: Any) -> JSONResponse:
    """Handles standard HTTPExceptions."""
    logger.warning(
        f"HTTP error on {request.method} {request.url.path}: "
        f"{exc.status_code} - {exc.detail}"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "errors": None,
        },
    )


async def validation_exception_handler(request: Request, exc: Any) -> JSONResponse:
    """Handles Pydantic validation exceptions and request validations."""
    logger.warning(
        f"Validation error on {request.method} {request.url.path}: {exc.errors()}"
    )
    # Format errors into a client-friendly key-value mapping
    formatted_errors = {}
    for error in exc.errors():
        loc = " -> ".join(str(loc_val) for loc_val in error.get("loc", []))
        formatted_errors[loc] = error.get("msg")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "message": "Validation failed for request input parameters.",
            "errors": formatted_errors,
        },
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catches all unhandled exceptions, logs traceback, and returns safe responses."""
    settings = get_settings()
    logger.exception(
        f"Unhandled system exception on {request.method} {request.url.path}: {str(exc)}"
    )

    message = "An unexpected server error occurred."
    errors_payload = None

    if settings.debug:
        message = str(exc)
        import traceback
        errors_payload = {"traceback": traceback.format_exc()}

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": message,
            "errors": errors_payload,
        },
    )
