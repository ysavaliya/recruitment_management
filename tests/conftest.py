"""Shared test setup."""

import os

# Settings load when the app is imported, so this must be set before that import.
os.environ["APP_NAME"] = "Recruitment Management System (test)"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
