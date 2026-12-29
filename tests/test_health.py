"""Tests for the health check."""

from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.main import app


def get_unreachable_db() -> Generator[Session]:
    # Nothing listens on port 1, so every query fails to connect.
    engine = create_engine("postgresql+psycopg://user:secret@127.0.0.1:1/missing_test")
    with Session(engine) as db:
        yield db


def test_health_returns_ok_when_database_is_up(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_health_returns_503_when_database_is_down(client: TestClient) -> None:
    app.dependency_overrides[get_db] = get_unreachable_db

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "The database is not available.",
            "details": [],
        }
    }
