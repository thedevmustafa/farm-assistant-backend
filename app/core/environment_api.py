"""
app/core/environment_api.py
────────────────────────────
Consolidated external environment data fetchers used across all features:
  - get_soil_map()        : Kaegro Soil API
  - fetch_nasa_data()     : NASA POWER 10-year historical climate
  - process_weather_data(): NASA data processor (seasonal averages)
  - get_location_name()   : BigDataCloud reverse geocoder
  - get_current_weather() : Open-Meteo live weather forecast

Previously duplicated across daily-ops-api, plant-advice-api, and
plant-planner-api with minor naming differences. Merged here into a
single authoritative module.
"""

import calendar
import requests
from datetime import datetime


# ── Soil ────────────────────────────────────────────────────────────────────

def get_soil_map(lat: float, lon: float) -> dict:
    """
    Fetches granular soil composition data from the Kaegro Soil API.

    Returns:
        dict with keys: ph_h2o, sand_pct, silt_pct, clay_pct
        or {"error": <message>} on failure.
    """
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        response = requests.get(
            f"https://www.kaegro.com/farms/api/soil?lat={lat}&lon={lon}",
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()

        p = data.get("physical") or {}
        c = data.get("chemical") or {}

        # Urban masking check
        if p.get("sand_pct") is None:
            return {"error": "Urban area or no data found at these coordinates."}

        sand = p.get("sand_pct", 0) or 0
        silt = p.get("silt_pct", 0) or 0
        clay = p.get("clay_pct")
        if clay is None:
            clay = round(max(100.0 - sand - silt, 0.0), 2)

        return {
            "ph_h2o":   c.get("ph_h2o", 0),
            "sand_pct": sand,
            "silt_pct": silt,
            "clay_pct": clay,
        }
    except Exception as e:
        return {"error": str(e)}


# ── NASA POWER Climate ───────────────────────────────────────────────────────

def fetch_nasa_data(lat: float, lon: float) -> dict:
    """
    Fetches raw 10-year monthly climate data from the NASA POWER API.
    Returns the raw JSON payload for subsequent processing.
    """
    try:
        start_year, end_year = 2015, 2025
        url = (
            "https://power.larc.nasa.gov/api/temporal/monthly/point?"
            f"parameters=T2M_MAX,T2M_MIN,PRECTOTCORR&community=AG&"
            f"longitude={lon}&latitude={lat}&start={start_year}&end={end_year}&format=JSON"
        )
        response = requests.get(url, timeout=20)
        return response.json()
    except Exception as e:
        return {"error": str(e)}


def process_weather_data(data: dict, season_months: list | None = None) -> dict:
    """
    Processes raw NASA POWER data into seasonal climate statistics.

    Args:
        data:           Raw NASA JSON payload from fetch_nasa_data().
        season_months:  Optional list of month numbers (1-12) representing the
                        crop's growing season. Defaults to the next 6 months.

    Returns:
        dict with keys: temp_min, temp_opt_min, temp_opt_max, temp_max,
                        total_precipitation, avg_temp_c, monthly_temps
        or {"error": <message>} on failure.
    """
    try:
        if "error" in data:
            return data

        if season_months:
            window = season_months
        else:
            start_m = datetime.now().month
            window = [(start_m + i - 1) % 12 + 1 for i in range(6)]

        start_year, end_year = 2015, 2025
        params = data.get("properties", {}).get("parameter", {})

        monthly_stats = {m: {"maxes": [], "mins": [], "rains": []} for m in range(1, 13)}

        for year in range(start_year, end_year + 1):
            for m in range(1, 13):
                key = f"{year}{str(m).zfill(2)}"
                if key in params.get("T2M_MAX", {}):
                    val_max  = params["T2M_MAX"][key]
                    val_min  = params["T2M_MIN"][key]
                    val_rain = params["PRECTOTCORR"][key]
                    if val_max > -900:
                        monthly_stats[m]["maxes"].append(val_max)
                    if val_min > -900:
                        monthly_stats[m]["mins"].append(val_min)
                    if val_rain > -900:
                        days_in_month = calendar.monthrange(year, m)[1]
                        monthly_stats[m]["rains"].append(val_rain * days_in_month)

        typical_monthly_mins  = [
            sum(monthly_stats[m]["mins"]) / len(monthly_stats[m]["mins"])
            for m in window if monthly_stats[m]["mins"]
        ]
        typical_monthly_maxes = [
            sum(monthly_stats[m]["maxes"]) / len(monthly_stats[m]["maxes"])
            for m in window if monthly_stats[m]["maxes"]
        ]
        typical_monthly_rains = [
            sum(monthly_stats[m]["rains"]) / len(monthly_stats[m]["rains"])
            for m in window if monthly_stats[m]["rains"]
        ]

        if not typical_monthly_maxes:
            return {"error": "No valid weather data returned for the given window."}

        avg_temp = round(
            (
                sum(typical_monthly_mins) / len(typical_monthly_mins)
                + sum(typical_monthly_maxes) / len(typical_monthly_maxes)
            )
            / 2,
            1,
        )

        all_monthly_temps = {}
        for m in range(1, 13):
            if monthly_stats[m]["mins"] and monthly_stats[m]["maxes"]:
                m_avg = (
                    sum(monthly_stats[m]["mins"]) / len(monthly_stats[m]["mins"])
                    + sum(monthly_stats[m]["maxes"]) / len(monthly_stats[m]["maxes"])
                ) / 2
                all_monthly_temps[str(m)] = round(m_avg, 2)

        return {
            "temp_min":            round(min(typical_monthly_mins), 2),
            "temp_opt_min":        round(sum(typical_monthly_mins) / len(typical_monthly_mins), 2),
            "temp_opt_max":        round(sum(typical_monthly_maxes) / len(typical_monthly_maxes), 2),
            "temp_max":            round(max(typical_monthly_maxes), 2),
            "total_precipitation": round(sum(typical_monthly_rains), 2),
            "avg_temp_c":          avg_temp,
            "monthly_temps":       all_monthly_temps,
        }
    except Exception as e:
        return {"error": str(e)}


# ── Reverse Geocoder ────────────────────────────────────────────────────────

def get_location_name(lat: float, lon: float) -> dict:
    """Uses BigDataCloud's free API to reverse-geocode coordinates."""
    try:
        url = (
            "https://api.bigdatacloud.net/data/reverse-geocode-client"
            f"?latitude={lat}&longitude={lon}&localityLanguage=en"
        )
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        city    = data.get("city") or data.get("locality", "Unknown City")
        state   = data.get("principalSubdivision", "")
        country = data.get("countryName", "Unknown Country")

        full_address = f"{city}, {state}, {country}".replace(", ,", ",")
        return {
            "full_address": full_address.strip(", "),
            "city":         city,
            "country":      country,
        }
    except Exception as e:
        return {"error": str(e)}


# ── Live Weather ────────────────────────────────────────────────────────────

def get_current_weather(lat: float, lon: float) -> dict:
    """
    Fetches today's precise weather data using the free Open-Meteo API.

    Returns:
        dict with keys: avg_temp, min_temp, max_temp, rain_prob,
                        precipitation_mm, wind_speed, humidity
        or {"error": <message>} on failure.
    """
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}&"
            "current=relative_humidity_2m&"
            "daily=temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,precipitation_sum,wind_speed_10m_max&"
            "timezone=auto&forecast_days=1"
        )
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        daily   = data.get("daily", {})
        current = data.get("current", {})

        max_t = daily.get("temperature_2m_max", [0])[0]
        min_t = daily.get("temperature_2m_min", [0])[0]

        return {
            "avg_temp":        round((max_t + min_t) / 2, 1),
            "min_temp":        min_t,
            "max_temp":        max_t,
            "rain_prob":       daily.get("precipitation_probability_max", [0])[0],
            "precipitation_mm":daily.get("precipitation_sum", [0])[0],
            "wind_speed":      daily.get("wind_speed_10m_max", [0])[0],
            "humidity":        current.get("relative_humidity_2m", 0),
        }
    except Exception as e:
        return {"error": str(e)}
