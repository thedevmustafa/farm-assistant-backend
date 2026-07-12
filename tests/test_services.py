"""
tests/test_services.py
──────────────────────
Unit tests validating core gateway feature logic.
"""

def test_daily_ops_planning(client):
    payload = {
        "lat": 36.62,
        "lon": -121.55,
        "crop_state": {
            "name": "Tomato",
            "stage": "Vegetative Growth"
        },
        "raw_db_logs": [
            {"task_type": "Irrigation", "date": "2026-07-09"}
        ]
    }
    response = client.post(
        "/daily-ops/api/v1/daily-plan",
        json=payload,
        headers={"X-API-Key": "test_gateway_secret_key"}
    )
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert "data" in json_data
    assert "tasks" in json_data["data"]
    assert len(json_data["data"]["tasks"]) > 0


def test_plant_advice_recommendations(client):
    payload = {
        "lat": 36.62,
        "lon": -121.55
    }
    response = client.post(
        "/plant-advice/api/v1/recommend",
        json=payload,
        headers={"X-API-Key": "test_gateway_secret_key"}
    )
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert "recommendations" in json_data["data"]
    assert len(json_data["data"]["recommendations"]) > 0


def test_plant_planner_calendar(client):
    payload = {
        "crop_id": 1379,
        "start_date_str": "2026-04-12",
        "lat": 36.62,
        "lon": -121.55
    }
    response = client.post(
        "/plant-planner/api/v1/generate_calendar",
        json=payload,
        headers={"X-API-Key": "test_gateway_secret_key"}
    )
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert "stages" in json_data["data"]
    assert len(json_data["data"]["stages"]) > 0
