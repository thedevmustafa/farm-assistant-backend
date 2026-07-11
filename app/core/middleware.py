"""
app/core/middleware.py
──────────────────────
Custom middleware layers for the API Gateway:
- Request/Response execution timing and routing loggers.
- Standard HTTP security headers enforcement.
"""

import time
import logging
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

logger = logging.getLogger("api_gateway")


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Intercepts HTTP requests, measures execution time,
    and logs request details (method, path, client IP, response code, RTT).
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        
        method = request.method
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"
        
        logger.info(f"Incoming request: {method} {path} from {client_ip}")
        
        try:
            response = await call_next(request)
            process_time_ms = (time.time() - start_time) * 1000
            logger.info(
                f"Request complete: {method} {path} - "
                f"Status: {response.status_code} in {process_time_ms:.2f}ms"
            )
            return response
        except Exception as e:
            process_time_ms = (time.time() - start_time) * 1000
            logger.error(
                f"Request failed: {method} {path} - "
                f"Error: {str(e)} in {process_time_ms:.2f}ms"
            )
            raise


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Appends recommended OWASP security headers to all outgoing responses.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        # CSP needs to allow CDNs for static assets when rendering Swagger UI
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https:;"
        )
        return response
