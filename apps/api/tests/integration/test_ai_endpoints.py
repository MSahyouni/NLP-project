def test_chat_endpoint(client, sample_message):
    """Test chat endpoint."""
    response = client.post(
        "/api/ai/chat",
        json={"message": sample_message}
    )
    assert response.status_code == 200
    assert "response" in response.json()
