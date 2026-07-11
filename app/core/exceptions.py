"""
app/core/exceptions.py
──────────────────────
Centralised exception handling for the API Gateway.
Ensures that all errors conform to the standard failure JSON structure:
{
  "success": false,
  "message": "...",
  "errors": {...}
}
Stack traces are never exposed in production.
"""

import logging
from typing import Any
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from app.core.config import get_settings

logger = logging.getLogger("api_gateway")


async def http_exception_handler(request: Request, exc: Any) -> JSONResponse:
    """Handles standard FastAPI HTTPExceptions."""
    logger.warning(f"HTTP error on {request.method} {request.url.path}: {exc.status_code} - {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "errors": None,
        },
    )


async def validation_exception_handler(request: Request, exc: Any) -> JSONResponse:
    """Handles Pydantic request validation exceptions."""
    logger.warning(f"Validation error on {request.method} {request.url.path}: {exc.errors()}")
    # Format errors into a client-friendly dictionary
    formatted_errors = {}
    for error in exc.errors():
        loc = " -> ".join(str(l) for l in error.get("loc", []))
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
    """Catches all unhandled exceptions, logs them, and hides stack traces from clients."""
    settings = get_settings()
    logger.exception(f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}")
    
    # Obscure the exact details in production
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
