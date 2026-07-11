"""
app/features/plant_planner/planner.py
──────────────────────────────────────
GDD (Growing Degree Day) based dynamic crop calendar engine.

Scalability features:
  - _GLOBAL_PLAN_CACHE holds all Appwrite baseline and ecocrop data in RAM.
    Zero database calls after startup.
  - The Appwrite client comes from the shared singleton in app.core.appwrite_client.
  - NASA data is fetched once per request (one HTTP call) and processed
    per-season in memory.
"""

import json
import datetime
from appwrite.query import Query

from app.core.appwrite_client import tables_db, database_id
from app.core.config import get_settings
from app.core.environment_api import (
    fetch_nasa_data,
    process_weather_data,
    get_location_name,
)

_settings = get_settings()

# ── In-memory cache (populated once at startup via lifespan) ─────────────────
_GLOBAL_PLAN_CACHE: dict = {}


def load_crops_into_memory() -> None:
    """
    Fetches baseline duration AND ecocrop rows from Appwrite and logically
    merges them globally in RAM.
    Called once during FastAPI lifespan startup.
    """
    global _GLOBAL_PLAN_CACHE

    baseline_table_id = _settings.appwrite_baseline_collection_id
    ecocrop_table_id  = _settings.appwrite_ecocrop_collection_id

    print("⏳ Initializing Appwrite Planner cache...")
    cache: dict = {}

    # 1. Fetch Baseline Durations (growth stages)
    limit, offset = 100, 0
    while True:
        response = tables_db.list_rows(
            database_id=database_id,
            table_id=baseline_table_id,
            queries=[Query.limit(limit), Query.offset(offset)],
        )
        rows = getattr(response, "rows", [])
        for row in rows:
            row_data    = getattr(row, "data", {})
            rid         = getattr(row, "$id", getattr(row, "id", None))
            info_raw    = row_data.get("info", "{}")
            crop_stages = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
            if rid:
                try:
                    cache[int(rid)] = crop_stages
                except ValueError:
                    print(f"⚠️ Skipping non-numeric row ID in baseline durations: {rid}")
        if len(rows) < limit:
            break
        offset += limit

    # 2. Fetch EcoCrops (temperature requirements & growing season months)
    offset = 0
    while True:
        response = tables_db.list_rows(
            database_id=database_id,
            table_id=ecocrop_table_id,
            queries=[Query.limit(limit), Query.offset(offset)],
        )
        rows = getattr(response, "rows", [])
        for row in rows:
            row_data = getattr(row, "data", {})
            rid      = getattr(row, "$id", getattr(row, "id", None))
            info_raw = row_data.get("info", "{}")
            crop_req = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
            if rid:
                try:
                    crop_id = int(rid)
                    if crop_id in cache:
                        cache[crop_id]["requirements"]           = crop_req.get("temperature_requirements_c", {})
                        cache[crop_id]["growing_season_months"]  = crop_req.get("growing_season_months", [])
                except ValueError:
                    print(f"⚠️ Skipping non-numeric row ID in ecocrops: {rid}")
        if len(rows) < limit:
            break
        offset += limit

    _GLOBAL_PLAN_CACHE = cache
    print(f"✅ PlantPlanner Ready! Loaded & merged {len(_GLOBAL_PLAN_CACHE)} crops into memory.")


# ── Engine Helpers ───────────────────────────────────────────────────────────

def _get_crop_data(crop_id: int) -> dict:
    """Fetches crop data directly from the RAM cache."""
    if not _GLOBAL_PLAN_CACHE:
        return {"error": "Server has not loaded Appwrite data yet."}
    crop = _GLOBAL_PLAN_CACHE.get(crop_id)
    if not crop:
        return {"error": f"Crop ID {crop_id} not found in database."}
    if "requirements" not in crop:
        return {"error": f"Crop ID {crop_id} has stages but is missing temperature constraints."}
    return crop


def _calculate_gdd_target(stage: dict, reqs: dict) -> float:
    """
    Dynamically calculates a GDD (Growing Degree Day) target from the
    existing min_days and the crop's optimal temperature range.
    """
    min_d = stage["min_days"]
    t_base = reqs["temp_min"]
    avg_opt = (reqs["temp_opt_min"] + reqs["temp_opt_max"]) / 2.0
    daily_optimal_gdd = max(0, avg_opt - t_base)
    return min_d * daily_optimal_gdd


# ── Main Calendar Generator ──────────────────────────────────────────────────

def generate_crop_calendar(
    crop_id: int,
    start_date_str: str,
    lat: float,
    lon: float,
) -> dict:
    """
    Generates a biologically-adjusted growing calendar using GDD simulation
    against 10-year NASA historical climate data.
    """
    crop_data = _get_crop_data(crop_id)
    if "error" in crop_data:
        return crop_data

    reqs   = crop_data["requirements"]
    stages = crop_data["stages"]

    t_base    = reqs["temp_min"]
    t_opt_min = reqs["temp_opt_min"]
    t_opt_max = reqs["temp_opt_max"]
    t_max     = reqs["temp_max"]

    # Fetch location name and NASA dataset once
    location_info = get_location_name(lat, lon)
    location_str  = location_info.get("full_address", f"{lat}, {lon}")

    nasa_data    = fetch_nasa_data(lat, lon)
    weather_data = process_weather_data(
        nasa_data, season_months=crop_data.get("growing_season_months")
    )

    seasonal_avg   = weather_data.get("avg_temp_c", 25.0)
    monthly_temps  = weather_data.get("monthly_temps", {})

    if t_opt_min <= seasonal_avg <= t_opt_max:
        overall_status = "Optimal"
    elif seasonal_avg < t_opt_min:
        overall_status = "Sub-optimal (Cold Expected)"
    else:
        overall_status = "Sub-optimal (Heat Expected)"

    current_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d")
    calendar_ui_data = {
        "ecocrop_id":               crop_id,
        "crop_name":                crop_data["common_name"],
        "location":                 location_str,
        "schedule_start":           start_date_str,
        "seasonal_avg_temp_celsius": seasonal_avg,
        "overall_status":           overall_status,
        "stages":                   [],
    }

    # Simulate day-by-day via Growing Degree Days
    for stage in stages:
        gdd_target       = _calculate_gdd_target(stage, reqs)
        accumulated_gdd  = 0.0
        start_dt         = current_date
        days_simulated   = 0
        max_sim_days     = stage.get("max_days", 100) * 3

        while accumulated_gdd < gdd_target and days_simulated < max_sim_days:
            month_str        = str(current_date.month)
            daily_temp       = monthly_temps.get(month_str, seasonal_avg)
            effective_temp   = min(daily_temp, t_max)
            daily_gdd        = max(0, effective_temp - t_base)
            accumulated_gdd += daily_gdd

            if accumulated_gdd < gdd_target:
                current_date   += datetime.timedelta(days=1)
                days_simulated += 1

        actual_duration = days_simulated + 1
        end_dt          = current_date

        calendar_ui_data["stages"].append({
            "stage_name":    stage["stage"],
            "start_date":    start_dt.strftime("%Y-%m-%d"),
            "end_date":      end_dt.strftime("%Y-%m-%d"),
            "duration_days": actual_duration,
        })

        current_date = end_dt + datetime.timedelta(days=1)

    return calendar_ui_data
