"""
app/features/plant_planner/schemas.py
──────────────────────────────────────
Pydantic request and response schemas for the Plant Planner (GDD Calendar) API.
"""

from typing import List
from pydantic import BaseModel, Field


class PlannerRequest(BaseModel):
    crop_id: int = Field(
        ...,
        description="EcoCrop ID of the crop generated from the recommender",
        examples=[1379],
    )
    start_date_str: str = Field(
        ...,
        description="ISO 8601 string of the proposed planting date (YYYY-MM-DD)",
        examples=["2026-04-12"],
    )
    lat: float = Field(..., description="Latitude of the land", examples=[36.62])
    lon: float = Field(..., description="Longitude of the land", examples=[-121.55])


class CalendarStage(BaseModel):
    stage_name: str = Field(..., examples=["Initial Stage"])
    start_date: str = Field(..., examples=["2026-04-12"])
    end_date: str = Field(..., examples=["2026-04-30"])
    duration_days: int = Field(..., examples=[19])


class PlantPlannerResponseData(BaseModel):
    ecocrop_id: int = Field(..., examples=[1379])
    crop_name: str = Field(..., examples=["Tomato"])
    location: str = Field(..., examples=["Salinas, California, USA"])
    schedule_start: str = Field(..., examples=["2026-04-12"])
    seasonal_avg_temp_celsius: float = Field(..., examples=[16.5])
    overall_status: str = Field(..., examples=["Optimal"])
    stages: List[CalendarStage]
