"""
app/core/config.py
──────────────────
Centralised configuration for the entire unified application.
All microservices read from this single source of truth.
Pydantic's BaseSettings pulls values from environment variables
(and a root-level .env file) at startup.
"""

import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── Appwrite (shared credentials) ──────────────────────────────────────
    appwrite_endpoint: str = "https://cloud.appwrite.io/v1"
    appwrite_project_id: str = ""
    appwrite_api_key: str = ""
    appwrite_database_id: str = ""

    # ── Per-feature collection IDs ──────────────────────────────────────────
    # Plant Advice
    appwrite_ecocrop_collection_id: str = "ecocrop_collection"
    appwrite_plant_collection_id: str = "plant_collection"

    # Plant Pathology
    appwrite_pathology_collection_id: str = "disease_profiles_collection"

    # Plant Planner
    appwrite_baseline_collection_id: str = "baseline_duration_collection"

    # ── Groq LLM (Daily Ops) ────────────────────────────────────────────────
    groq_api_key: str = ""

    # ── API Gateway Security ────────────────────────────────────────────────
    api_key: str = "farming_secret_key_2026"

    # ── Server config ───────────────────────────────────────────────────────
    version: str = "2.0.0"
    workers: int = 4
    port: int = 8000
    debug: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Returns the singleton Settings instance.
    Using lru_cache means the .env file is only parsed once per process,
    which is safe because Gunicorn's --preload loads it in the master
    and all forked workers share the cached value via CoW memory.
    """
    return Settings()
