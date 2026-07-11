"""
app/features/daily_ops/service.py
──────────────────────────────────
Service layer for the Daily Ops Task Engine.
Acts as the intermediary between routers and business logic engines.
"""

from typing import Dict, List, Any
from app.features.daily_ops.logic_engine import run_daily_ops_engine


def generate_daily_plan(
    lat: float,
    lon: float,
    crop_state: Dict[str, Any],
    raw_db_logs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Runs the Daily Ops logic engine with provided parameters.
    """
    return run_daily_ops_engine(
        lat=lat,
        lon=lon,
        crop_state=crop_state,
        raw_db_logs=raw_db_logs,
    )
