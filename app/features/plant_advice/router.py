"""
app/features/plant_advice/router.py
────────────────────────────────────
FastAPI router for the Plant Advice (Crop Recommendation) API.
"""

from fastapi import APIRouter, HTTPException

from app.core.schemas import StandardResponse
from app.features.plant_advice.schemas import LocationRequest, PlantAdviceResponseData
from app.features.plant_advice.service import get_best_crops

router = APIRouter(tags=["Plant Advice"])


@router.post(
    "/api/v1/recommend",
    response_model=StandardResponse[PlantAdviceResponseData],
    summary="Get Top 3 Crop Recommendations",
)
def recommend_crops(request: LocationRequest):
    """
    Evaluates real-time NASA climate and soil data against the cached Appwrite
    database to dynamically score the best crops suitable for the coordinates.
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
        raise HTTPException(status_code=500, detail=str(e))
