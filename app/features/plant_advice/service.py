"""
app/features/plant_advice/recommender.py
──────────────────────────────────────────
Fuzzy-logic crop recommendation engine.

Scalability features:
  - _GLOBAL_CROPS_CACHE holds the full Appwrite dataset in RAM after startup.
    Subsequent requests do zero database round-trips.
  - fetch_nasa_data() is called once per request; seasonal weather is computed
    from that single payload using a local in-memory cache keyed on the month
    tuple — avoiding redundant slicing across similar seasons.
  - The Appwrite client comes from the shared singleton in app.core.appwrite_client.
"""

import json
from appwrite.query import Query

from app.core.appwrite_client import tables_db, database_id
from app.core.config import get_settings
from app.core.environment_api import (
    get_soil_map,
    fetch_nasa_data,
    process_weather_data,
    get_location_name,
)

_settings = get_settings()

# ── In-memory cache (populated once at startup via lifespan) ─────────────────
_GLOBAL_CROPS_CACHE: list = []


def load_crops_into_memory() -> None:
    """
    Fetches all crop rows from Appwrite and stores them globally to remove
    query latency from every recommendation request.
    Called once during FastAPI lifespan startup.
    """
    global _GLOBAL_CROPS_CACHE

    ecocrop_table_id  = _settings.appwrite_ecocrop_collection_id
    plant_table_id    = _settings.appwrite_plant_collection_id

    print("⏳ Initializing Appwrite crop cache... this takes a moment on startup.")

    # 1. Fetch creative metadata (descriptions and img_urls)
    print("   ↳ Fetching creative metadata...")
    metadata_map: dict = {}
    limit, offset = 100, 0
    while True:
        response = tables_db.list_rows(
            database_id=database_id,
            table_id=plant_table_id,
            queries=[Query.limit(limit), Query.offset(offset)],
        )
        rows = getattr(response, "rows", [])
        for row in rows:
            row_data = getattr(row, "data", {})
            eid = str(getattr(row, "$id", getattr(row, "id", None)))
            metadata_map[eid] = {
                "plant_name":  row_data.get("plant_name"),
                "description": row_data.get("description"),
                "img_url":     row_data.get("img_url"),
            }
        if len(rows) < limit:
            break
        offset += limit

    # 2. Fetch biological requirements from ecocrop_collection
    print("   ↳ Fetching biological requirements...")
    crops: list = []
    limit, offset = 100, 0
    while True:
        response = tables_db.list_rows(
            database_id=database_id,
            table_id=ecocrop_table_id,
            queries=[Query.limit(limit), Query.offset(offset)],
        )
        rows = getattr(response, "rows", [])
        for row in rows:
            row_data = getattr(row, "data", {})
            info_raw = row_data.get("info", "{}")
            crop = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
            eid  = str(getattr(row, "$id", getattr(row, "id", None)))
            crop["ecocrop_id"] = eid
            if eid in metadata_map:
                crop["creative_plant_name"]  = metadata_map[eid]["plant_name"]
                crop["creative_description"] = metadata_map[eid]["description"]
                crop["creative_img_url"]     = metadata_map[eid]["img_url"]
            crops.append(crop)
        if len(rows) < limit:
            break
        offset += limit

    _GLOBAL_CROPS_CACHE = crops
    print(f"✅ PlantAdvice Ready! Loaded {len(_GLOBAL_CROPS_CACHE)} crops with enriched metadata.")


# ── Scoring Functions ────────────────────────────────────────────────────────

def trapezoidal_score(value, abs_min, opt_min, opt_max, abs_max) -> float:
    """
    Scores a value from 0.0 to 1.0 using a trapezoidal membership function.
    Returns 1.0 inside [opt_min, opt_max], 0.0 outside [abs_min, abs_max],
    and a linear ramp in between.
    """
    if value is None or abs_min is None or opt_min is None or opt_max is None or abs_max is None:
        return 0.0
    try:
        value, abs_min, opt_min, opt_max, abs_max = (
            float(value), float(abs_min), float(opt_min), float(opt_max), float(abs_max)
        )
    except (ValueError, TypeError):
        return 0.0

    if opt_min <= value <= opt_max:
        return 1.0
    if value <= abs_min or value >= abs_max:
        return 0.0
    if abs_min < value < opt_min:
        return 1.0 if opt_min == abs_min else (value - abs_min) / (opt_min - abs_min)
    if opt_max < value < abs_max:
        return 1.0 if abs_max == opt_max else (abs_max - value) / (abs_max - opt_max)
    return 0.0


def triangle_score(value, abs_min, opt_min, opt_max, abs_max) -> float:
    """
    Scores relying on a central peak. Returns exactly 1.0 only at the absolute
    middle of opt_min and opt_max, decaying linearly to 0 at margins.
    Prevents every crop from defaulting to 100% suitability for wide soil ranges.
    """
    if value is None or abs_min is None or opt_min is None or opt_max is None or abs_max is None:
        return 0.0
    try:
        value, abs_min, opt_min, opt_max, abs_max = (
            float(value), float(abs_min), float(opt_min), float(opt_max), float(abs_max)
        )
    except (ValueError, TypeError):
        return 0.0

    opt_center = (opt_min + opt_max) / 2.0
    if value == opt_center:
        return 1.0
    if value <= abs_min or value >= abs_max:
        return 0.0
    if abs_min < value < opt_center:
        return 1.0 if opt_center == abs_min else (value - abs_min) / (opt_center - abs_min)
    if opt_center < value < abs_max:
        return 1.0 if abs_max == opt_center else (abs_max - value) / (abs_max - opt_center)
    return 0.0


# ── Main Recommendation Function ─────────────────────────────────────────────

def get_best_crops(lat: float, lon: float) -> dict:
    """
    Fetches environmental data, scores crops against their requirements,
    and returns a structured payload with the top 3 recommendations.
    """
    crops = _GLOBAL_CROPS_CACHE
    if not crops:
        return {
            "status": "error",
            "message": "Crop cache is empty. The server has not finished syncing with Appwrite.",
        }

    # Fetch soil data (same for all crops at this location)
    soil_data = get_soil_map(lat, lon)
    if "error" in soil_data:
        return {"status": "error", "message": f"Soil Data Error: {soil_data['error']}"}

    # Fetch NASA dataset once; build an in-request memory cache for seasonal slices
    nasa_data = fetch_nasa_data(lat, lon)
    weather_cache: dict = {}

    def get_cached_weather(season_months):
        key = tuple(season_months) if season_months else "default"
        if key not in weather_cache:
            weather_cache[key] = process_weather_data(nasa_data, season_months=season_months)
        return weather_cache[key]

    annual_wx = get_cached_weather([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
    climate_summary = (
        {
            "avg_temperature_c":      annual_wx.get("avg_temp_c"),
            "avg_annual_rainfall_mm": annual_wx.get("total_precipitation"),
        }
        if "error" not in annual_wx
        else {"note": "Annual climate data unavailable"}
    )

    recommendations: list = []

    for crop in crops:
        season_months = crop.get("growing_season_months")
        weather_data  = get_cached_weather(season_months)

        if "error" in weather_data:
            continue

        # Weather scoring
        t_req = crop.get("temperature_requirements_c") or {}
        p_req = crop.get("precipitation_mm") or {}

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

        # Soil scoring
        s_req = crop.get("soil_requirements") or {}
        ph_score   = triangle_score(soil_data.get("ph_h2o"),   s_req.get("ph_h2o_min"),  s_req.get("ph_h2o_opt_min"),  s_req.get("ph_h2o_opt_max"),  s_req.get("ph_h2o_max"))
        sand_score = triangle_score(soil_data.get("sand_pct"), s_req.get("sand_pct_min"), s_req.get("sand_pct_opt_min"), s_req.get("sand_pct_opt_max"), s_req.get("sand_pct_max"))
        silt_score = triangle_score(soil_data.get("silt_pct"), s_req.get("silt_pct_min"), s_req.get("silt_pct_opt_min"), s_req.get("silt_pct_opt_max"), s_req.get("silt_pct_max"))
        clay_score = triangle_score(soil_data.get("clay_pct"), s_req.get("clay_pct_min"), s_req.get("clay_pct_opt_min"), s_req.get("clay_pct_opt_max"), s_req.get("clay_pct_max"))

        if ph_score == 0.0:
            soil_total_score = 0.0
        else:
            soil_scores = [ph_score, max(sand_score, 0.1), max(silt_score, 0.1), max(clay_score, 0.1)]
            avg_soil    = sum(soil_scores) / 4
            min_factor  = 0.5 + 0.5 * min(soil_scores)
            soil_total_score = avg_soil * min_factor

        final_score = (weather_total_score * 0.60) + (soil_total_score * 0.40)
        suitability_pct = final_score * 100

        if suitability_pct > 0:
            recommendations.append({
                "ecocrop_id":      crop.get("ecocrop_id"),
                "name":            crop.get("creative_plant_name") or crop.get("common_name", "Unknown"),
                "scientific_name": crop.get("scientific_name", "Unknown"),
                "category":        crop.get("category", "Uncategorized"),
                "description":     crop.get("creative_description") or crop.get("description", ""),
                "image_url":       crop.get("creative_img_url") or crop.get("image_url", ""),
                "match_metrics": {
                    "overall_score":       round(suitability_pct, 1),
                    "weather_suitability": round(weather_total_score * 100, 1),
                    "soil_suitability":    round(soil_total_score * 100, 1),
                    "component_scores": {
                        "temp_min": round(temp_min_score * 100, 1),
                        "temp_max": round(temp_max_score * 100, 1),
                        "rainfall": round(rain_score * 100, 1),
                        "ph":       round(ph_score * 100, 1),
                        "sand":     round(sand_score * 100, 1),
                        "silt":     round(silt_score * 100, 1),
                        "clay":     round(clay_score * 100, 1),
                    },
                },
            })

    recommendations.sort(key=lambda x: x["match_metrics"]["overall_score"], reverse=True)
    location_info = get_location_name(lat, lon)

    return {
        "status": "success",
        "location": {
            "address":   location_info.get("full_address", ""),
            "latitude":  lat,
            "longitude": lon,
        },
        "climate_summary":  climate_summary,
        "soil_data":        soil_data,
        "recommendations":  recommendations[:3],
    }
