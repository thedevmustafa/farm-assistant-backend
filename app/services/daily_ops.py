"""
app/services/daily_ops.py
─────────────────────────
Farming daily tasks scheduler engine.
Calculates deterministic rule parameters, pulls weather/soil data, and queries Groq LLM
for personalized tasks matching the crop growth lifecycle stage.
"""

import json
import logging
from datetime import date, datetime
from typing import Dict, List, Any
from groq import Groq

from app.core.config import get_settings
from app.services.environment import get_soil_map, get_current_weather

logger = logging.getLogger("api_gateway")
_groq_client = None


def _get_groq_client() -> Groq:
    """Lazily instantiates the Groq client."""
    global _groq_client
    if _groq_client is None:
        settings = get_settings()
        _groq_client = Groq(api_key=settings.groq_api_key)
    return _groq_client


def _days_since(date_str: str) -> int:
    """Return days elapsed since a given YYYY-MM-DD date string."""
    try:
        task_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (date.today() - task_date).days
    except ValueError as e:
        logger.error(f"Date formatting error in days_since('{date_str}'): {e}")
        return 999


def _get_last_events(raw_db_logs: list) -> dict:
    """
    Returns a mapping of task_type -> days_since_last_occurrence.
    """
    last = {}
    for log in (raw_db_logs or []):
        task_type = log.get("task_type")
        date_val = log.get("date")
        if task_type and date_val:
            days = _days_since(date_val)
            if task_type not in last or days < last[task_type]:
                last[task_type] = days
    return last


def _classify_soil(soil: dict) -> str:
    """Return a simple soil texture label and irrigation implication."""
    sand = soil.get("sand_pct", 0) or 0
    clay = soil.get("clay_pct", 0) or 0

    if sand >= 70:
        return "Sandy (drains fast — needs frequent, smaller irrigations)"
    elif clay >= 40:
        return "Clay (holds water — risk of waterlogging; reduce irrigation frequency)"
    elif sand >= 50:
        return "Sandy Loam (moderate drainage — standard irrigation schedule)"
    elif clay >= 25:
        return "Clay Loam (moderate retention — irrigate cautiously)"
    else:
        return "Loam / Silt Loam (ideal balance — irrigate when topsoil dries)"


def _compute_irrigation_urgency(soil: dict, weather: dict, last_events: dict) -> str:
    """Returns a human-readable urgency string for irrigation."""
    rain_prob = weather.get("rain_prob", 0) or 0
    precip_mm = weather.get("precipitation_mm", 0) or 0
    humidity = weather.get("humidity", 0) or 0
    sand_pct = soil.get("sand_pct", 0) or 0
    clay_pct = soil.get("clay_pct", 0) or 0
    last_irrig = last_events.get("Irrigation", 999)

    if rain_prob > 40:
        return "BLOCKED: Rain probability > 40%. Skip irrigation today."
    if precip_mm > 5:
        return "BLOCKED: Significant rain already falling today (>5 mm). Skip irrigation."
    if last_irrig <= 2:
        return f"BLOCKED: Irrigated only {last_irrig} day(s) ago. Too soon regardless of soil."

    score = 0
    if sand_pct >= 70:
        score += 3
    elif sand_pct >= 50:
        score += 1

    if clay_pct >= 40:
        score -= 2
    elif clay_pct >= 25:
        score -= 1

    if last_irrig >= 5:
        score += 3
    elif last_irrig >= 3:
        score += 1

    if humidity < 40:
        score += 1
    elif humidity > 75:
        score -= 1

    if score >= 4:
        return "HIGH: Soil likely dry. Irrigation is strongly recommended today."
    elif score >= 2:
        return "MEDIUM: Moderate moisture stress. Irrigate if topsoil feels dry."
    else:
        return "LOW: Conditions do not urgently require irrigation today."


def _compute_spray_block(weather: dict) -> str:
    """Returns a spray status string based on hard rules."""
    wind = weather.get("wind_speed", 0) or 0
    rain_p = weather.get("rain_prob", 0) or 0

    if wind > 15:
        return f"BLOCKED: Wind speed {wind} km/h exceeds 15 km/h limit. Do NOT spray."
    if rain_p > 20:
        return f"BLOCKED: Rain probability {rain_p}% exceeds 20% threshold. Do NOT spray."
    return f"CLEAR: Wind {wind} km/h, rain {rain_p}%. Spraying is permitted today."


def _compute_fertilize_status(crop_stage: str, last_events: dict) -> str:
    """Checks fertilization eligibility based on stage and cooldown."""
    allowed_stages = {"Vegetative Growth", "Fruit Development"}
    last_fert = last_events.get("Fertilization", 999)

    if crop_stage not in allowed_stages:
        return f"BLOCKED: Fertilization not advised in '{crop_stage}' stage."
    if last_fert < 14:
        return f"BLOCKED: Fertilized {last_fert} days ago. Wait {14 - last_fert} more day(s)."
    return f"CLEAR: In '{crop_stage}' stage and last fertilized {last_fert} days ago. Eligible."


def _compute_maintenance_blocks(last_events: dict, weather: dict) -> dict:
    """Hard blocks for routine maintenance to prevent the AI from generating fluff."""
    blocks = {}

    last_canopy = last_events.get("Canopy Management", 999)
    blocks["Canopy Management"] = (
        f"BLOCKED: Pruned/Managed canopy only {last_canopy} days ago."
        if last_canopy <= 3
        else "CLEAR"
    )

    last_insp = last_events.get("Inspection", 999)
    rain_p = weather.get("rain_prob", 0) or 0
    blocks["Inspection"] = (
        f"BLOCKED: Inspected {last_insp} days ago and weather is stable."
        if (last_insp <= 2 and rain_p < 50)
        else "CLEAR: Regular inspection permitted."
    )

    last_pest = last_events.get("Pest & Disease Control", 999)
    blocks["Pest & Disease Control"] = (
        f"BLOCKED: Applied pest/disease control {last_pest} days ago (wait at least 5 days)."
        if last_pest <= 5
        else "CLEAR: Pest control permitted if biological risk exists."
    )

    return blocks


def build_farm_history_summary(raw_db_logs: list) -> str:
    """Builds a human-readable farm history string."""
    if not raw_db_logs:
        return "No prior tasks logged."
    last_events = _get_last_events(raw_db_logs)
    lines = [f"  - Last {task}: {days} day(s) ago" for task, days in sorted(last_events.items())]
    return "\n".join(lines)


def generate_daily_plan(
    lat: float,
    lon: float,
    crop_state: Dict[str, Any],
    raw_db_logs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Main orchestrator: extracts environment metrics, runs deterministic rules,
    and asks Groq LLM to format a JSON checklist matching constraints.
    """
    logger.info(f"Generating daily plan for crop={crop_state.get('name')} at ({lat}, {lon})...")

    # 1. Pull current environmental states
    weather = get_current_weather(lat, lon)
    soil = get_soil_map(lat, lon)

    if "error" in weather:
        logger.warning(f"Weather fetch returned error: {weather['error']}")
        weather = {}
    if "error" in soil:
        logger.warning(f"Soil fetch returned error: {soil['error']}")
        soil = {}

    crop_name = crop_state.get("name", "Unknown Crop")
    crop_stage = crop_state.get("stage", "Unknown Stage")

    # 2. Process deterministic rules
    last_events = _get_last_events(raw_db_logs)
    history_summary = build_farm_history_summary(raw_db_logs)
    soil_label = _classify_soil(soil)
    irrig_urgency = _compute_irrigation_urgency(soil, weather, last_events)
    spray_status = _compute_spray_block(weather)
    fertilize_status = _compute_fertilize_status(crop_stage, last_events)
    maint_blocks = _compute_maintenance_blocks(last_events, weather)

    # 3. Formulate prompts
    system_prompt = """
You are the Daily Operations Engine for a precision agriculture system.
Your job is to generate a REALISTIC, actionable, and highly intelligent daily task plan for a farmer.

CRITICAL INSTRUCTIONS:
1. CROP CONTEXT: Think deeply about the specific crop (e.g., Tomatoes need pruning/trellising; Corn needs nitrogen side-dressing). Tailor tasks completely to the crop's biology and current stage.
2. CLIMATE RESPONSE: If temperatures are extreme (e.g., > 35°C or < 5°C), immediately prioritize Climate Protection (e.g., applying mulch, frost covers, or shade nets).
3. HARD RULES: You will receive pre-computed agronomic rule results (marked BLOCKED or CLEAR).
   - "BLOCKED" = You MUST NOT include that task.
   - "CLEAR" = Eligible, but only include if it makes sense for the crop stage and weather.
4. NO FLUFF LIMITATION: Farmers are busy. DO NOT invent low-priority busy-work tasks.
   - NEVER suggest "Checking the irrigation system" just because irrigation is blocked.
   - If maintenance rules are BLOCKED, completely skip them.
   - If conditions are totally fine and recent tasks cover the needs, return an EMPTY tasks array [].

RESPOND IN THIS EXACT JSON FORMAT (no markdown, no extra keys):
{
  "daily_summary": "A friendly, expert 2-sentence agronomist summary of the day's overall outlook based on weather, soil, and crop stage.",
  "tasks": [
    {
      "task_type": "Irrigation | Nutrient Management | Pest & Disease Control | Canopy Management | Soil Health | Harvesting | General Maintenance | Climate Protection | Inspection",
      "title": "Short, specific action (e.g., 'Prune tomato suckers' or 'Set up frost covers')",
      "description": "Precise biological and environmental reasoning.",
      "suggested_time": "Morning | Afternoon | Evening",
      "priority": "High | Medium | Low"
    }
  ]
}
"""

    user_prompt = f"""
=== CROP CONTEXT ===
Crop:   {crop_name}
Stage:  {crop_stage}
Date:   {date.today().strftime("%d %B %Y")}

=== TODAY'S WEATHER (Live — Open-Meteo) ===
  Avg Temp:       {weather.get('avg_temp', 'N/A')}°C  (Low {weather.get('min_temp', 'N/A')}°C / High {weather.get('max_temp', 'N/A')}°C)
  Rain Chance:    {weather.get('rain_prob', 'N/A')}%
  Rain Today:     {weather.get('precipitation_mm', 'N/A')} mm
  Wind Speed:     {weather.get('wind_speed', 'N/A')} km/h
  Humidity:       {weather.get('humidity', 'N/A')}%

=== SOIL DATA (Kaegro) ===
  Texture:  {soil_label}
  Sand:     {soil.get('sand_pct', 'N/A')}%  |  Clay: {soil.get('clay_pct', 'N/A')}%  |  Silt: {soil.get('silt_pct', 'N/A')}%
  Soil pH:  {soil.get('ph_h2o', 'N/A')}

=== FARM HISTORY ===
{history_summary}

=== PRE-COMPUTED RULE RESULTS (MUST FOLLOW) ===
  Irrigation Status:      {irrig_urgency}
  Spraying Wind Rule:     {spray_status}
  Fertilization Status:   {fertilize_status}
  Canopy Mgmt Status:     {maint_blocks['Canopy Management']}
  Inspection Status:      {maint_blocks['Inspection']}
  Pest/Disease Status:    {maint_blocks['Pest & Disease Control']}

Now generate the daily task list based strictly on the above data and rules.
If everything is BLOCKED or not urgently needed, simply return an empty tasks list [].
"""

    # 4. Invoke LLM client
    try:
        groq_client = _get_groq_client()
        logger.info("Sending prompt to Groq (llama-3.1-8b-instant)...")
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model="llama-3.1-8b-instant",
            temperature=0.05,
            response_format={"type": "json_object"},
        )
        content = chat_completion.choices[0].message.content
        if content is None:
            raise ValueError("Groq API returned empty response content.")

        result = json.loads(content)

        # 5. Safety boundary check: verify AI adhered to blocked constraints
        blocked_types = set()
        if "BLOCKED" in irrig_urgency:
            blocked_types |= {"Irrigation", "General Maintenance"}
        if "BLOCKED" in spray_status or "BLOCKED" in maint_blocks["Pest & Disease Control"]:
            blocked_types |= {"Pest & Disease Control", "Spraying"}
        if "BLOCKED" in fertilize_status:
            blocked_types |= {"Nutrient Management", "Fertilization"}
        if "BLOCKED" in maint_blocks["Canopy Management"]:
            blocked_types.add("Canopy Management")
        if "BLOCKED" in maint_blocks["Inspection"]:
            blocked_types.add("Inspection")

        result["tasks"] = [
            t for t in result.get("tasks", [])
            if t.get("task_type") not in blocked_types
        ]

        if "daily_summary" not in result:
            result["daily_summary"] = f"Here is the optimized plan for your {crop_name}."

        # Keep server log of debug output
        logger.info(
            f"Optimized daily plan rules details: "
            f"Irrigation={irrig_urgency}, Spray={spray_status}, Fertilization={fertilize_status}"
        )

        # Save private server debug payload for endpoint trace, later stripped in router
        result["_debug"] = {
            "irrigation_rule": irrig_urgency,
            "spray_rule": spray_status,
            "fertilize_rule": fertilize_status,
            "soil_label": soil_label,
            "weather_live": weather,
            "soil_live": soil,
        }

        return result

    except Exception as e:
        logger.error(f"Groq daily-plan generation failed: {e}")
        return {"tasks": [], "error": str(e)}
