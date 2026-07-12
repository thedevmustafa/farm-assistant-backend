"""
app/api/routers/plant_planner.py
───────────────────────────────
FastAPI router for the Plant Planner (GDD Crop Calendar) API.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.schemas.common import StandardResponse
from app.schemas.plant_planner import PlannerRequest, PlantPlannerResponseData
from app.services.plant_planner import generate_crop_calendar

logger = logging.getLogger("api_gateway")
router = APIRouter(tags=["Plant Planner"])


@router.post(
    "/api/v1/generate_calendar",
    response_model=StandardResponse[PlantPlannerResponseData],
    summary="Generate GDD-Adjusted Growing Schedule",
)
def run_planner(request: PlannerRequest):
    """
    Evaluates temperature tolerances and statically-defined baselines to return
    a biologically-adjusted, days-based calendar of crop growth events.
    """
    try:
        schedule = generate_crop_calendar(
            crop_id=request.crop_id,
            start_date_str=request.start_date_str,
            lat=request.lat,
            lon=request.lon,
        )
        if "error" in schedule:
            raise HTTPException(status_code=400, detail=schedule["error"])

        data = PlantPlannerResponseData(
            ecocrop_id=schedule["ecocrop_id"],
            crop_name=schedule["crop_name"],
            location=schedule["location"],
            schedule_start=schedule["schedule_start"],
            seasonal_avg_temp_celsius=schedule["seasonal_avg_temp_celsius"],
            overall_status=schedule["overall_status"],
            stages=schedule["stages"],
        )

        return StandardResponse(
            success=True,
            message="Crop calendar generated successfully.",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in run_planner endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))
