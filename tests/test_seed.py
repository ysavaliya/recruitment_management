"""Tests for the sample data script."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.database import Base, SessionLocal
from scripts.seed import seed
from tests.helpers import create_user, get_auth_headers


def count_rows() -> dict[str, int]:
    with SessionLocal() as db:
        return {
            table.name: db.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }


def run_seed() -> None:
    with SessionLocal() as db:
        seed(db)


def test_seed_twice_does_not_create_duplicates(client: TestClient) -> None:
    run_seed()
    first_count = count_rows()

    run_seed()

    assert count_rows() == first_count
    assert first_count == {
        "jobs": 3,
        "candidates": 3,
        "applications": 5,
        "application_history": 12,
        "interviews": 2,
        "users": 0,
        "refresh_tokens": 0,
        "login_attempts": 0,
    }

    # Only HR can see the closed job.
    create_user("hr@example.com")
    response = client.get(
        "/api/v1/jobs?status=closed", headers=get_auth_headers(client, "hr@example.com")
    )
    assert response.json()["total"] == 1
