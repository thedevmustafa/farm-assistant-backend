"""
app/main.py
───────────
Root entrypoint for the Farm Assistant Unified Modular Monolith.
Manages application lifespan events, register routers, loads middlewares, and serves the landing page.
"""

import os
import time
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.middleware import LoggingMiddleware, SecurityHeadersMiddleware
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    general_exception_handler,
)
from app.api.router import api_router
from app.repositories.appwrite import appwrite_repo
from app.ml.disease_classifier import disease_classifier

# Setup standard logger
logger = setup_logging()

# Track start time for health check uptime computation
START_TIME = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: Populates Appwrite memory caches and warms up PyTorch weights to optimize RTT.
    """
    logger.info("Unified Farm Assistant Gateway is starting up...")

    # 1. Prime plant advice crops cache
    try:
        appwrite_repo.load_crops_cache()
    except Exception as e:
        logger.error(f"Plant Advice cache loading failed: {e}")

    # 2. Prime GDD crop planning durations cache
    try:
        appwrite_repo.load_plans_cache()
    except Exception as e:
        logger.error(f"Plant Planner cache loading failed: {e}")

    # 3. Prime pathology disease diagnostics cache
    try:
        appwrite_repo.load_disease_profiles_cache()
    except Exception as e:
        logger.error(f"Plant Pathology cache loading failed: {e}")

    # 4. Lazy-load/Warm up PyTorch classification model weights
    try:
        disease_classifier.load_model()
    except Exception as e:
        logger.error(f"PyTorch MobileNetV2 weight initialization failed: {e}")

    logger.info("Application gateway caches fully initialized. Ready for operations.")
    yield
    logger.info("Unified Farm Assistant Gateway shutting down.")


# Init config settings
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Unified modular entrypoint for agricultural task planning, recommendation, and pathology.",
    version=settings.version,
    lifespan=lifespan,
    # Disable OpenAPI public schemas and interactive docs
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

# ── CORS Middleware ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Custom Middlewares ────────────────────────────────────────────────────────
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(LoggingMiddleware)

# ── Global Exception Handlers ──────────────────────────────────────────────────
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# ── Mount Static Assets and HTML Templates ─────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# ── Register Routing Consolidator ──────────────────────────────────────────────
app.include_router(api_router)


# ── Root Gateway Landing Page ─────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def landing_page(request: Request):
    """
    Gateway dashboard rendering interactive landing documentation.
    """
    host_header = request.headers.get("host", f"localhost:{settings.port}")
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": settings.app_name,
            "version": settings.version,
            "license": "MIT",
            "host": host_header,
        },
    )


# ── Health Status Verification ────────────────────────────────────────────────
@app.get("/health", tags=["System"], summary="Gateway Health Check")
def health_check():
    """
    Public health status verification (X-API-Key header is NOT required).
    """
    uptime_seconds = time.time() - START_TIME
    return {
        "status": "healthy",
        "application": settings.app_name,
        "version": settings.version,
        "uptime": f"{uptime_seconds:.2f}s",
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
