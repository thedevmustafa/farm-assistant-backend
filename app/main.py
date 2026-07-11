"""
app/main.py
────────────
Root FastAPI application for the Farming Assistant Unified API Gateway.
Coordinates lifespans, mounts global middlewares, registers consolidated routers,
and serves the documentation landing page.
"""

import os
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

# ── Feature Cache Initialisers ───────────────────────────────────────────────
from app.features.plant_advice.service import load_crops_into_memory as load_advice_cache
from app.features.plant_planner.service import load_crops_into_memory as load_planner_cache
from app.features.plant_pathology.service import (
    load_disease_profiles_into_memory,
)

# ── Set up logging singleton ──────────────────────────────────────────────────
logger = setup_logging()

# ── Lifespan Context Manager ──────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: Populates Appwrite memory caches for fast, database-free querying.
    All services inherit the loaded memory spaces via Copy-on-Write forking.
    """
    logger.info("Farming Assistant API Gateway is starting up...")

    # 1. Warm up Plant Advice Cache
    try:
        load_advice_cache()
    except Exception as e:
        logger.error(f"PlantAdvice cache priming failed: {e}")

    # 2. Warm up Plant Planner Cache
    try:
        load_planner_cache()
    except Exception as e:
        logger.error(f"PlantPlanner cache priming failed: {e}")

    # 3. Warm up Plant Pathology Cache
    try:
        load_disease_profiles_into_memory()
    except Exception as e:
        logger.error(f"PlantPathology cache priming failed: {e}")

    logger.info("Gateway caches fully initialized. Ready for requests.")
    yield
    logger.info("Gateway shutting down.")


# ── Initialize root application ──────────────────────────────────────────────
settings = get_settings()

app = FastAPI(
    title="Farming Assistant API Gateway",
    description="Unified entrypoint for agricultural planning, advice, pathology, and GDD calendars.",
    version=settings.version,
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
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

# ── Exception Handlers Registration ───────────────────────────────────────────
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# ── Mount Static Files and Templates ──────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# ── Include Consolidated Business Router ──────────────────────────────────────
app.include_router(api_router)


# ── Root Gateway Endpoints ───────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def landing_page(request: Request):
    """ Gateway landing page rendering the Jinja2 template documentation. """
    host_header = request.headers.get("host", "localhost:8000")
    
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": "Farm Assistant",
            "version": "2.0.0",
            "license": "MIT",
            "host": host_header,
        },
    )


@app.get("/health", tags=["System"], summary="Gateway Health Check")
def health_check():
    """ Public health status verification (API Key not required). """
    return {
        "status": "healthy",
        "version": "1.0.0"
    }
