"""Helpers shared by the test files."""

from typing import Any

from fastapi.testclient import TestClient

JOBS_URL = "/api/v1/jobs"
CANDIDATES_URL = "/api/v1/candidates"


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
