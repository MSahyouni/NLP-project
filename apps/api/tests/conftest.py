"""Test Fixtures and Configuration."""

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_message():
    return "Hello, how can I help you?"
