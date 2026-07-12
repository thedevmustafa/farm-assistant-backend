"""
app/api/routers/plant_advice.py
───────────────────────────────
FastAPI router for the Plant Advice (Crop Recommendation) API.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.schemas.common import StandardResponse
from app.schemas.plant_advice import LocationRequest, PlantAdviceResponseData
from app.services.plant_advice import get_best_crops

logger = logging.getLogger("api_gateway")
router = APIRouter(tags=["Plant Advice"])


@router.post(
    "/api/v1/recommend",
    response_model=StandardResponse[PlantAdviceResponseData],
    summary="Get Top 3 Crop Recommendations",
)
def recommend_crops(request: LocationRequest):
    """
    Evaluates real-time NASA climate and soil data against cached eco-crop profiles
    to dynamically score the best crops suitable for the coordinates.
    """
    try:
        result = get_best_crops(request.lat, request.lon)
        if result.get("status") == "error":
            raise HTTPException(status_code=500, detail=result.get("message"))

        data = PlantAdviceResponseData(
            location=result["location"],
            climate_summary=result["climate_summary"],
            soil_data=result["soil_data"],
            recommendations=result["recommendations"],
        )

        return StandardResponse(
            success=True,
            message="Crop recommendations generated successfully.",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in recommend_crops endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))
