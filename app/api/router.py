"""
app/api/router.py
─────────────────
Consolidated api router registry.
Integrates sub-features and registers X-API-Key security validations.
"""

from fastapi import APIRouter, Depends

from app.core.security import verify_api_key
from app.api.routers.daily_ops import router as daily_ops_router
from app.api.routers.plant_advice import router as plant_advice_router
from app.api.routers.plant_pathology import router as plant_pathology_router
from app.api.routers.plant_planner import router as plant_planner_router

api_router = APIRouter()

# Register each modular router under a secure prefix
api_router.include_router(
    daily_ops_router,
    prefix="/daily-ops",
    dependencies=[Depends(verify_api_key)],
)
api_router.include_router(
    plant_advice_router,
    prefix="/plant-advice",
    dependencies=[Depends(verify_api_key)],
)
api_router.include_router(
    plant_pathology_router,
    prefix="/plant-pathology",
    dependencies=[Depends(verify_api_key)],
)
api_router.include_router(
    plant_planner_router,
    prefix="/plant-planner",
    dependencies=[Depends(verify_api_key)],
)
