"""
app/features/plant_planner/router.py
──────────────────────────────────────
FastAPI router for the Plant Planner (GDD Crop Calendar) API.
"""

from fastapi import APIRouter, HTTPException

from app.core.schemas import StandardResponse
from app.features.plant_planner.schemas import PlannerRequest, PlantPlannerResponseData
from app.features.plant_planner.service import generate_crop_calendar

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
        raise HTTPException(status_code=500, detail=str(e))
