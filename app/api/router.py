"""
app/api/router.py
──────────────────
Consolidated router for the API Gateway.
Includes all feature routers under their respective prefixes
and applies the verify_api_key security dependency to them.
"""

from fastapi import APIRouter, Depends

from app.core.dependencies import verify_api_key
from app.features.daily_ops.router import router as daily_ops_router
from app.features.plant_advice.router import router as plant_advice_router
from app.features.plant_pathology.router import router as plant_pathology_router
from app.features.plant_planner.router import router as plant_planner_router

api_router = APIRouter()

# Register each independent service router under its prefix.
# All paths under these prefixes require a valid API Key header.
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
