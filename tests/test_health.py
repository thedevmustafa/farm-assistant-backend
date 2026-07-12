"""
tests/test_health.py
───────────────────
Unit tests for the public /health check endpoint.
"""

def test_health_check_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["status"] == "healthy"
    assert "application" in json_data
    assert "version" in json_data
    assert "uptime" in json_data
    assert "timestamp" in json_data
