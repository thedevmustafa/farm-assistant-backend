"""
tests/conftest.py
──────────────────
Pytest configuration file.
Sets up mock environment variables, instantiates MagicMock services for Appwrite, Groq, and weather APIs,
and exposes a FastAPI test client fixture.
"""

import os
from unittest.mock import MagicMock

# Inject test environment variables before importing main application
os.environ["API_KEY"] = "test_gateway_secret_key"
os.environ["GROQ_API_KEY"] = "test_groq_key"
os.environ["MODEL_PATH"] = "app/ml/model_assets/mobilenetv2_plant.pth"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["DEBUG"] = "True"

# Import environment service and apply mocks before main app imports to avoid import-binding bypass
import app.services.environment as env_service
env_service.get_soil_map = MagicMock(return_value={
    "ph_h2o": 6.5,
    "sand_pct": 40.0,
    "silt_pct": 40.0,
    "clay_pct": 20.0
})
env_service.get_current_weather = MagicMock(return_value={
    "avg_temp": 22.0,
    "min_temp": 15.0,
    "max_temp": 28.0,
    "rain_prob": 10,
    "precipitation_mm": 0.0,
    "wind_speed": 8.0,
    "humidity": 60.0
})
env_service.fetch_nasa_data = MagicMock(return_value={})
env_service.process_weather_data = MagicMock(return_value={
    "temp_min": 12.0,
    "temp_opt_min": 18.0,
    "temp_opt_max": 24.0,
    "temp_max": 30.0,
    "total_precipitation": 800.0,
    "avg_temp_c": 21.0,
    "monthly_temps": {str(m): 21.0 for m in range(1, 13)}
})
env_service.get_location_name = MagicMock(return_value={
    "full_address": "Salinas, California, USA",
    "city": "Salinas",
    "country": "USA"
})

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.repositories.appwrite import appwrite_repo
import app.services.daily_ops as daily_ops_service


@pytest.fixture(scope="session", autouse=True)
def mock_appwrite_repo():
    """Mock the Appwrite repository to bypass remote queries."""
    appwrite_repo.load_crops_cache = MagicMock()
    appwrite_repo.load_plans_cache = MagicMock()
    appwrite_repo.load_disease_profiles_cache = MagicMock()

    appwrite_repo.get_crops = MagicMock(return_value=[
        {
            "ecocrop_id": "1379",
            "common_name": "Tomato",
            "scientific_name": "Solanum lycopersicum",
            "category": "Vegetables",
            "growing_season_months": [4, 5, 6, 7, 8],
            "temperature_requirements_c": {
                "temp_min": 10.0,
                "temp_opt_min": 18.0,
                "temp_opt_max": 25.0,
                "temp_max": 35.0
            },
            "precipitation_mm": {
                "rain_min": 300,
                "rain_opt_min": 600,
                "rain_opt_max": 1000,
                "rain_max": 1500
            },
            "soil_requirements": {
                "ph_h2o_min": 5.0,
                "ph_h2o_opt_min": 6.0,
                "ph_h2o_opt_max": 7.0,
                "ph_h2o_max": 8.0,
                "sand_pct_min": 10,
                "sand_pct_opt_min": 30,
                "sand_pct_opt_max": 60,
                "sand_pct_max": 80,
                "silt_pct_min": 10,
                "silt_pct_opt_min": 20,
                "silt_pct_opt_max": 50,
                "silt_pct_max": 70,
                "clay_pct_min": 5,
                "clay_pct_opt_min": 10,
                "clay_pct_opt_max": 30,
                "clay_pct_max": 40,
            },
            "creative_plant_name": "Tomato",
            "creative_description": "Mocked tomato description",
            "creative_img_url": "http://example.com/tomato.jpg"
        }
    ])

    appwrite_repo.get_plan_crop = MagicMock(return_value={
        "common_name": "Tomato",
        "requirements": {
            "temp_min": 10.0,
            "temp_opt_min": 18.0,
            "temp_opt_max": 25.0,
            "temp_max": 35.0
        },
        "growing_season_months": [4, 5, 6, 7, 8],
        "stages": [
            {"stage": "Initial Stage", "min_days": 20, "max_days": 30},
            {"stage": "Crop Development", "min_days": 30, "max_days": 40},
        ]
    })

    appwrite_repo.get_disease_profile = MagicMock(return_value={
        "common_name": "Tomato Yellow Leaf Curl Virus",
        "scientific_name": "Begomovirus",
        "symptoms": "Yellowing and curling leaf margins",
        "organic_control": "Predatory beetles",
        "chemical_control": "Insecticide",
        "severity": "High"
    })


@pytest.fixture(scope="session", autouse=True)
def mock_environment_apis():
    """Mock external environmental APIs."""
    pass


@pytest.fixture(scope="session", autouse=True)
def mock_groq_llm():
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = MagicMock(
        choices=[
            MagicMock(
                message=MagicMock(
                    content='{"daily_summary": "Good weather summary.", "tasks": [{"task_type": "Irrigation", "title": "Irrigate tomato fields", "description": "Need to maintain hydration.", "suggested_time": "Morning", "priority": "High"}]}'
                )
            )
        ]
    )
    daily_ops_service._get_groq_client = MagicMock(return_value=mock_client)


@pytest.fixture
def client():
    """Test client session fixture."""
    with TestClient(app) as c:
        yield c
