"""
app/services/plant_advice.py
────────────────────────────
Fuzzy-logic crop recommendation service.
Analyzes real-time soil chemistry and historical climate variables to rank suitability of crops.
Uses database-free in-memory caching via the AppwriteRepository.
"""

import logging
from typing import Dict, Any

from app.repositories.appwrite import appwrite_repo
from app.services.environment import (
    get_soil_map,
    fetch_nasa_data,
    process_weather_data,
    get_location_name,
)

logger = logging.getLogger("api_gateway")


def trapezoidal_score(value: Any, abs_min: Any, opt_min: Any, opt_max: Any, abs_max: Any) -> float:
    """
    Scores a value from 0.0 to 1.0 using a trapezoidal membership function.
    Returns 1.0 inside [opt_min, opt_max], 0.0 outside [abs_min, abs_max].
    """
    if value is None or abs_min is None or opt_min is None or opt_max is None or abs_max is None:
        return 0.0
    try:
        val = float(value)
        a_min = float(abs_min)
        o_min = float(opt_min)
        o_max = float(opt_max)
        a_max = float(abs_max)
    except (ValueError, TypeError):
        return 0.0

    if o_min <= val <= o_max:
        return 1.0
    if val <= a_min or val >= a_max:
        return 0.0
    if a_min < val < o_min:
        return 1.0 if o_min == a_min else (val - a_min) / (o_min - a_min)
    if o_max < val < a_max:
        return 1.0 if a_max == o_max else (a_max - val) / (a_max - o_max)
    return 0.0


def triangle_score(value: Any, abs_min: Any, opt_min: Any, opt_max: Any, abs_max: Any) -> float:
    """
    Scores relying on a central peak. Returns exactly 1.0 only at the absolute
    middle of opt_min and opt_max, decaying linearly to 0 at margins.
    """
    if value is None or abs_min is None or opt_min is None or opt_max is None or abs_max is None:
        return 0.0
    try:
        val = float(value)
        a_min = float(abs_min)
        o_min = float(opt_min)
        o_max = float(opt_max)
        a_max = float(abs_max)
    except (ValueError, TypeError):
        return 0.0

    opt_center = (o_min + o_max) / 2.0
    if val == opt_center:
        return 1.0
    if val <= a_min or val >= a_max:
        return 0.0
    if a_min < val < opt_center:
        return 1.0 if opt_center == a_min else (val - a_min) / (opt_center - a_min)
    if opt_center < val < a_max:
        return 1.0 if a_max == opt_center else (a_max - val) / (a_max - opt_center)
    return 0.0


def get_best_crops(lat: float, lon: float) -> dict:
    """
    Scores crops requirements against geographical soil parameters and climate forecasts.
    Returns:
        dict containing recommendations, location labels, climate summaries, and soil features.
    """
    crops = appwrite_repo.get_crops()
    if not crops:
        logger.warning("get_best_crops called, but Appwrite crop cache is empty.")
        return {
            "status": "error",
            "message": "Crop cache is empty. The server has not finished syncing with Appwrite.",
        }

    # 1. Fetch soil map (shared across all crops scoring)
    soil_data = get_soil_map(lat, lon)
    if "error" in soil_data:
        return {"status": "error", "message": f"Soil Data Error: {soil_data['error']}"}

    # 2. Fetch NASA POWER climate once
    nasa_data = fetch_nasa_data(lat, lon)
    weather_cache: Dict[Any, Dict[str, Any]] = {}

    def get_cached_weather(season_months: list | None) -> dict:
        key = tuple(season_months) if season_months else "default"
        if key not in weather_cache:
            weather_cache[key] = process_weather_data(nasa_data, season_months=season_months)
        return weather_cache[key]

    # Calculate overall climate metrics for the summary
    annual_wx = get_cached_weather([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
    climate_summary = (
        {
            "avg_temperature_c": annual_wx.get("avg_temp_c"),
            "avg_annual_rainfall_mm": annual_wx.get("total_precipitation"),
        }
        if "error" not in annual_wx
        else {"note": "Annual climate data unavailable"}
    )

    recommendations = []

    # 3. Score crops suitability
    for crop in crops:
        season_months = crop.get("growing_season_months")
        weather_data = get_cached_weather(season_months)

        if "error" in weather_data:
            continue

        t_req = crop.get("temperature_requirements_c") or {}
        p_req = crop.get("precipitation_mm") or {}

        # Minimum temperature tolerance score
        t_min_val = t_req.get("temp_min")
        if t_min_val is not None:
            try:
                t_min_val = float(t_min_val)
                margin = weather_data.get("temp_min", 0.0) - t_min_val
                temp_min_score = 0.0 if margin < 0 else min(1.0, margin / 5.0)
            except (ValueError, TypeError):
                temp_min_score = 0.0
        else:
            temp_min_score = 0.0

        temp_max_score = trapezoidal_score(
            weather_data.get("temp_opt_max"),
            t_req.get("temp_min"), t_req.get("temp_opt_min"),
            t_req.get("temp_opt_max"), t_req.get("temp_max"),
        )
        rain_score = trapezoidal_score(
            weather_data.get("total_precipitation"),
            p_req.get("rain_min"), p_req.get("rain_opt_min"),
            p_req.get("rain_opt_max"), p_req.get("rain_max"),
        )

        weather_total_score = (
            0.0
            if (temp_min_score == 0.0 or temp_max_score == 0.0 or rain_score == 0.0)
            else (temp_min_score + temp_max_score + rain_score) / 3
        )

        # Soil chemistry and texture scoring
        s_req = crop.get("soil_requirements") or {}
        ph_score = triangle_score(soil_data.get("ph_h2o"), s_req.get("ph_h2o_min"), s_req.get("ph_h2o_opt_min"), s_req.get("ph_h2o_opt_max"), s_req.get("ph_h2o_max"))
        sand_score = triangle_score(soil_data.get("sand_pct"), s_req.get("sand_pct_min"), s_req.get("sand_pct_opt_min"), s_req.get("sand_pct_opt_max"), s_req.get("sand_pct_max"))
        silt_score = triangle_score(soil_data.get("silt_pct"), s_req.get("silt_pct_min"), s_req.get("silt_pct_opt_min"), s_req.get("silt_pct_opt_max"), s_req.get("silt_pct_max"))
        clay_score = triangle_score(soil_data.get("clay_pct"), s_req.get("clay_pct_min"), s_req.get("clay_pct_opt_min"), s_req.get("clay_pct_opt_max"), s_req.get("clay_pct_max"))

        if ph_score == 0.0:
            soil_total_score = 0.0
        else:
            soil_scores = [ph_score, max(sand_score, 0.1), max(silt_score, 0.1), max(clay_score, 0.1)]
            avg_soil = sum(soil_scores) / 4
            min_factor = 0.5 + 0.5 * min(soil_scores)
            soil_total_score = avg_soil * min_factor

        # Weighted final suitability calculation
        final_score = (weather_total_score * 0.60) + (soil_total_score * 0.40)
        suitability_pct = final_score * 100

        if suitability_pct > 0:
            recommendations.append({
                "ecocrop_id": crop.get("ecocrop_id"),
                "name": crop.get("creative_plant_name") or crop.get("common_name", "Unknown"),
                "scientific_name": crop.get("scientific_name", "Unknown"),
                "category": crop.get("category", "Uncategorized"),
                "description": crop.get("creative_description") or crop.get("description", ""),
                "image_url": crop.get("creative_img_url") or crop.get("image_url", ""),
                "match_metrics": {
                    "overall_score": round(suitability_pct, 1),
                    "weather_suitability": round(weather_total_score * 100, 1),
                    "soil_suitability": round(soil_total_score * 100, 1),
                    "component_scores": {
                        "temp_min": round(temp_min_score * 100, 1),
                        "temp_max": round(temp_max_score * 100, 1),
                        "rainfall": round(rain_score * 100, 1),
                        "ph": round(ph_score * 100, 1),
                        "sand": round(sand_score * 100, 1),
                        "silt": round(silt_score * 100, 1),
                        "clay": round(clay_score * 100, 1),
                    },
                },
            })

    # Sort results to get best suitability first
    recommendations.sort(key=lambda x: x["match_metrics"]["overall_score"], reverse=True)
    location_info = get_location_name(lat, lon)

    return {
        "status": "success",
        "location": {
            "address": location_info.get("full_address", ""),
            "latitude": lat,
            "longitude": lon,
        },
        "climate_summary": climate_summary,
        "soil_data": soil_data,
        "recommendations": recommendations[:3],
    }
