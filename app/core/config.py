"""
app/core/config.py
──────────────────
Centralised configuration for the entire unified application.
Loads configurations from environment variables or a local .env file.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── Appwrite Credentials ──────────────────────────────────────────────────
    appwrite_endpoint: str = "https://cloud.appwrite.io/v1"
    appwrite_project_id: str = ""
    appwrite_api_key: str = ""
    appwrite_database_id: str = ""

    # ── Appwrite Collections ──────────────────────────────────────────────────
    appwrite_ecocrop_collection_id: str = "ecocrop_collection"
    appwrite_plant_collection_id: str = "plant_collection"
    appwrite_pathology_collection_id: str = "disease_profiles_collection"
    appwrite_baseline_collection_id: str = "baseline_duration_collection"

    # ── Groq LLM API ──────────────────────────────────────────────────────────
    groq_api_key: str = ""

    # ── Security ──────────────────────────────────────────────────────────────
    api_key: str = "farming_secret_key_2026"

    # ── Server Configuration ──────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    log_file: str = "logs/app.log"
    model_path: str = "app/ml/model_assets/mobilenetv2_plant.pth"
    app_name: str = "Farm Assistant API Gateway"
    version: str = "2.0.0"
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
    Parsed from environment variables once and cached.
    """
    return Settings()
