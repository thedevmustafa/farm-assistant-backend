"""
app/features/daily_ops/router.py
──────────────────────────────────
FastAPI router for the Daily Ops Task Engine.
"""

from fastapi import APIRouter, HTTPException

from app.core.schemas import StandardResponse
from app.features.daily_ops.schemas import (
    DailyPlanRequest,
    DailyPlanData,
)
from app.features.daily_ops.service import generate_daily_plan

router = APIRouter(tags=["Daily Ops"])


@router.post(
    "/api/v1/daily-plan",
    response_model=StandardResponse[DailyPlanData],
    summary="Generate Today's Farm Plan",
)
def generate_daily_plan_endpoint(request: DailyPlanRequest):
    """
    Evaluates live environmental conditions against strict agronomic rules,
    then generates a contextual list of farming tasks for the day.
    """
    try:
        crop_state_dict = request.crop_state.model_dump()
        logs_list = [log.model_dump() for log in request.raw_db_logs]

        daily_plan = generate_daily_plan(
            lat=request.lat,
            lon=request.lon,
            crop_state=crop_state_dict,
            raw_db_logs=logs_list,
        )

        if "error" in daily_plan:
            raise HTTPException(status_code=500, detail=daily_plan["error"])

        # Strip debug payload before sending to client
        debug_info = daily_plan.pop("_debug", None)
        if debug_info:
            print(f"--- SERVER LOG: Rules Processed for {crop_state_dict['name']} ---")
            print(debug_info)

        data = DailyPlanData(
            daily_summary=daily_plan.get("daily_summary", "Here is your plan for the day."),
            tasks=daily_plan.get("tasks", []),
        )

        return StandardResponse(
            success=True,
            message="Daily plan generated successfully.",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
