"""
app/services/plant_planner.py
─────────────────────────────
GDD (Growing Degree Day) based dynamic crop calendar engine.
Calculates crop development stages based on cumulative daily temperatures.
"""

import logging
import datetime

from app.repositories.appwrite import appwrite_repo
from app.services.environment import (
    fetch_nasa_data,
    process_weather_data,
    get_location_name,
)

logger = logging.getLogger("api_gateway")


def _calculate_gdd_target(stage: dict, reqs: dict) -> float:
    """
    Dynamically calculates a GDD (Growing Degree Day) target from the
    existing min_days and the crop's optimal temperature range.
    """
    min_d = stage.get("min_days", 0)
    t_base = reqs.get("temp_min", 0.0)
    opt_min = reqs.get("temp_opt_min", 20.0)
    opt_max = reqs.get("temp_opt_max", 30.0)
    avg_opt = (opt_min + opt_max) / 2.0
    daily_optimal_gdd = max(0.0, avg_opt - t_base)
    return min_d * daily_optimal_gdd


def generate_crop_calendar(
    crop_id: int,
    start_date_str: str,
    lat: float,
    lon: float,
) -> dict:
    """
    Generates GDD-adjusted stage calendars by simulating weather on historical averages.
    """
    logger.info(f"Generating calendar for crop_id={crop_id} at ({lat}, {lon}) starting {start_date_str}...")

    # 1. Fetch crop configuration from cache
    crop_data = appwrite_repo.get_plan_crop(crop_id)
    if not crop_data:
        logger.warning(f"Planner crop lookup failed for crop_id={crop_id}")
        return {"error": f"Crop ID {crop_id} not found in database configurations."}

    reqs = crop_data.get("requirements", {})
    stages = crop_data.get("stages", [])

    if not reqs or not stages:
        logger.warning(f"Planner crop_id={crop_id} is missing requirements or stages.")
        return {"error": f"Crop ID {crop_id} has invalid requirements or stages structure."}

    t_base = reqs.get("temp_min", 0.0)
    t_opt_min = reqs.get("temp_opt_min", 20.0)
    t_opt_max = reqs.get("temp_opt_max", 30.0)
    t_max = reqs.get("temp_max", 40.0)

    # 2. Fetch location address and NASA monthly averages
    location_info = get_location_name(lat, lon)
    location_str = location_info.get("full_address", f"{lat}, {lon}")

    nasa_data = fetch_nasa_data(lat, lon)
    weather_data = process_weather_data(
        nasa_data, season_months=crop_data.get("growing_season_months")
    )

    seasonal_avg = weather_data.get("avg_temp_c", 25.0)
    monthly_temps = weather_data.get("monthly_temps", {})

    # Evaluate general growth status suitability
    if t_opt_min <= seasonal_avg <= t_opt_max:
        overall_status = "Optimal"
    elif seasonal_avg < t_opt_min:
        overall_status = "Sub-optimal (Cold Expected)"
    else:
        overall_status = "Sub-optimal (Heat Expected)"

    try:
        current_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d")
    except ValueError as e:
        logger.error(f"Failed parsing start date '{start_date_str}': {e}")
        return {"error": f"Invalid start_date_str. Use format YYYY-MM-DD. Error: {str(e)}"}

    calendar_ui_data = {
        "ecocrop_id": crop_id,
        "crop_name": crop_data.get("common_name", "Unknown"),
        "location": location_str,
        "schedule_start": start_date_str,
        "seasonal_avg_temp_celsius": seasonal_avg,
        "overall_status": overall_status,
        "stages": [],
    }

    # 3. Simulate day-by-day GDD accumulations
    for stage in stages:
        gdd_target = _calculate_gdd_target(stage, reqs)
        accumulated_gdd = 0.0
        start_dt = current_date
        days_simulated = 0
        max_sim_days = stage.get("max_days", 100) * 3

        while accumulated_gdd < gdd_target and days_simulated < max_sim_days:
            month_str = str(current_date.month)
            daily_temp = monthly_temps.get(month_str, seasonal_avg)
            effective_temp = min(daily_temp, t_max)
            daily_gdd = max(0.0, effective_temp - t_base)
            accumulated_gdd += daily_gdd

            if accumulated_gdd < gdd_target:
                current_date += datetime.timedelta(days=1)
                days_simulated += 1

        actual_duration = days_simulated + 1
        end_dt = current_date

        calendar_ui_data["stages"].append({
            "stage_name": stage.get("stage", "Unknown Stage"),
            "start_date": start_dt.strftime("%Y-%m-%d"),
            "end_date": end_dt.strftime("%Y-%m-%d"),
            "duration_days": actual_duration,
        })

        current_date = end_dt + datetime.timedelta(days=1)

    return calendar_ui_data
