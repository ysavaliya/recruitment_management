"""Helpers shared by the test files."""

from typing import Any

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.models.user import UserRole, UserStatus
from app.schemas.auth import SignupRequest
from app.services import user_service

JOBS_URL = "/api/v1/jobs"
CANDIDATES_URL = "/api/v1/candidates"
PASSWORD = "correct horse battery"

# The moves needed to bring a new application to each status.
STEPS_TO_STATUS = {
    "applied": [],
    "under_review": ["under_review"],
    "shortlisted": ["under_review", "shortlisted"],
    "rejected": ["rejected"],
    "selected": ["under_review", "shortlisted", "selected"],
}


def build_job_data(**changes: Any) -> dict[str, Any]:
    data = {
        "title": "Backend Developer",
        "department": "Engineering",
        "description": "Build and maintain our APIs.",
        "required_skills": ["Python", "SQL"],
        "min_experience_years": 2,
        "location": "Ahmedabad",
    }
    return data | changes


def create_job(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post(JOBS_URL, json=build_job_data(**changes))
    assert response.status_code == 201
    return response.json()


def build_candidate_data(**changes: Any) -> dict[str, Any]:
    data = {
        "name": "Asha Patel",
        "email": "asha@example.com",
        "phone": "+919876543210",
        "education": "B.Tech in Computer Science",
        "experience_years": 3,
        "skills": ["Python", "SQL"],
        "resume_url": "https://example.com/resumes/asha.pdf",
        "resume_summary": "Backend developer.",
    }
    return data | changes


def create_candidate(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post(CANDIDATES_URL, json=build_candidate_data(**changes))
    assert response.status_code == 201
    return response.json()


def get_error_fields(response: Any) -> list[str]:
    assert response.status_code == 422
    return [detail["field"] for detail in response.json()["error"]["details"]]


def create_application_with_status(client: TestClient, status: str, **changes: Any) -> int:
    """Apply for a new job, move the application to the status, and return its id."""
    job = create_job(client)
    response = client.post(f"{JOBS_URL}/{job['id']}/apply", json=build_candidate_data(**changes))
    application_id = response.json()["application_id"]
    for step in STEPS_TO_STATUS[status]:
        response = client.patch(
            f"/api/v1/applications/{application_id}/status", json={"status": step}
        )
        assert response.status_code == 200
    return application_id


def create_user(
    email: str, role: UserRole | None = UserRole.HR, status: UserStatus = UserStatus.ACTIVE
) -> int:
    """Save a user with the shared test password, and return its id."""
    data = SignupRequest(name="Test User", email=email, password=PASSWORD)
    with SessionLocal() as db:
        return user_service.add_user(db, data, status, role).id


def log_in(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return response.json()


def get_auth_headers(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    """Log in and return the header that protected APIs need."""
    return {"Authorization": f"Bearer {log_in(client, email, password)['access_token']}"}
