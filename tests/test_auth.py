"""
tests/test_auth.py
──────────────────
Unit tests for API key verification headers (X-API-Key).
"""

def test_endpoints_require_api_key(client):
    # Missing Header
    response = client.post("/daily-ops/api/v1/daily-plan", json={})
    assert response.status_code == 401
    
    # Invalid API Key
    response = client.post(
        "/daily-ops/api/v1/daily-plan",
        json={},
        headers={"X-API-Key": "incorrect_key"}
    )
    assert response.status_code == 403


def test_endpoints_accept_valid_api_key(client):
    # Providing correct API key (passes authorization check, fails validation because body is empty, which is 422!)
    response = client.post(
        "/daily-ops/api/v1/daily-plan",
        json={},
        headers={"X-API-Key": "test_gateway_secret_key"}
    )
    assert response.status_code == 422
