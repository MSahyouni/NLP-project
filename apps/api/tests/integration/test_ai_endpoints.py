def test_ai_health_endpoint(client):
    """Test AI health endpoint."""
    response = client.get("/ai/health")
    assert response.status_code == 200
    payload = response.json()
    assert "status" in payload
