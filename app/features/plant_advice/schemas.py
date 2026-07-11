"""
app/features/plant_advice/schemas.py
──────────────────────────────────────
Pydantic request and response schemas for the Plant Advice (Crop Recommendation) API.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class LocationRequest(BaseModel):
    lat: float = Field(..., description="Latitude of the land", examples=[36.62])
    lon: float = Field(..., description="Longitude of the land", examples=[-121.55])


class LocationInfo(BaseModel):
    address: str = Field(..., examples=["Salinas, California, USA"])
    latitude: float = Field(..., examples=[36.62])
    longitude: float = Field(..., examples=[-121.55])


class ClimateSummary(BaseModel):
    avg_temperature_c: Optional[float] = Field(None, examples=[18.5])
    avg_annual_rainfall_mm: Optional[float] = Field(None, examples=[450.2])
    note: Optional[str] = Field(None, examples=["Annual climate data unavailable"])


class SoilData(BaseModel):
    ph_h2o: float = Field(..., examples=[6.5])
    sand_pct: float = Field(..., examples=[45.0])
    silt_pct: float = Field(..., examples=[35.0])
    clay_pct: float = Field(..., examples=[20.0])


class ComponentScores(BaseModel):
    temp_min: float = Field(..., examples=[80.0])
    temp_max: float = Field(..., examples=[95.0])
    rainfall: float = Field(..., examples=[90.0])
    ph: float = Field(..., examples=[100.0])
    sand: float = Field(..., examples=[85.0])
    silt: float = Field(..., examples=[90.0])
    clay: float = Field(..., examples=[95.0])


class MatchMetrics(BaseModel):
    overall_score: float = Field(..., examples=[88.5])
    weather_suitability: float = Field(..., examples=[87.3])
    soil_suitability: float = Field(..., examples=[90.1])
    component_scores: ComponentScores


class CropRecommendation(BaseModel):
    ecocrop_id: str = Field(..., examples=["1379"])
    name: str = Field(..., examples=["Tomato"])
    scientific_name: str = Field(..., examples=["Solanum lycopersicum"])
    category: str = Field(..., examples=["Vegetables"])
    description: str = Field(..., examples=["Widely grown warm-season fruit vegetable."])
    image_url: str = Field(..., examples=["https://example.com/tomato.jpg"])
    match_metrics: MatchMetrics


class PlantAdviceResponseData(BaseModel):
    location: LocationInfo
    climate_summary: ClimateSummary
    soil_data: SoilData
    recommendations: List[CropRecommendation]
