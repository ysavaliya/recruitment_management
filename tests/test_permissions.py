"""Tests for who can use each API."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import UserRole
from tests.helpers import (
    build_candidate_data,
    create_application_with_status,
    create_job,
    create_user,
    get_auth_headers,
)

PUBLIC = {None, "interviewer", "hr", "admin"}
LOGGED_IN = {"interviewer", "hr", "admin"}
HR = {"hr", "admin"}
ADMIN = {"admin"}

# Who can use each route. None means without login.
ACCESS = {
    "GET /health": PUBLIC,
    "POST /api/v1/auth/signup": PUBLIC,
    "POST /api/v1/auth/login": PUBLIC,
    "POST /api/v1/auth/refresh": PUBLIC,
    "POST /api/v1/auth/logout": PUBLIC,
    "GET /api/v1/auth/me": LOGGED_IN,
    "POST /api/v1/auth/change-password": LOGGED_IN,
    "GET /api/v1/users": ADMIN,
    "GET /api/v1/users/{user_id}": ADMIN,
    "PATCH /api/v1/users/{user_id}": ADMIN,
    "POST /api/v1/users/{user_id}/reset-password": ADMIN,
    "GET /api/v1/jobs": PUBLIC,
    "GET /api/v1/jobs/{job_id}": PUBLIC,
    "POST /api/v1/jobs/{job_id}/apply": PUBLIC,
    "POST /api/v1/jobs": HR,
    "PATCH /api/v1/jobs/{job_id}": HR,
    "POST /api/v1/jobs/{job_id}/close": HR,
    "GET /api/v1/jobs/{job_id}/applications": HR,
    "GET /api/v1/jobs/{job_id}/summary": HR,
    "POST /api/v1/candidates": HR,
    "GET /api/v1/candidates": HR,
    "GET /api/v1/candidates/{candidate_id}": HR,
    "PATCH /api/v1/candidates/{candidate_id}": HR,
    "GET /api/v1/candidates/{candidate_id}/applications": HR,
    "POST /api/v1/applications": HR,
    "GET /api/v1/applications": HR,
    "GET /api/v1/applications/{application_id}": LOGGED_IN,
    "PATCH /api/v1/applications/{application_id}/status": HR,
    "GET /api/v1/applications/{application_id}/history": HR,
    "POST /api/v1/applications/{application_id}/interviews": HR,
    "GET /api/v1/applications/{application_id}/interviews": HR,
    "GET /api/v1/interviews/mine": LOGGED_IN,
    "GET /api/v1/interviews/{interview_id}": LOGGED_IN,
    "POST /api/v1/interviews/{interview_id}/feedback": LOGGED_IN,
    "PATCH /api/v1/interviews/{interview_id}": HR,
    "POST /api/v1/interviews/{interview_id}/cancel": HR,
}

INTERVIEWS_URL = "/api/v1/interviews"
INTERVIEWER = "interviewer@example.com"
OTHER_INTERVIEWER = "other@example.com"
FEEDBACK = {"feedback": "Good SQL skills."}

Headers = dict[str, str]


@pytest.fixture
def headers(client: TestClient) -> dict[str | None, Headers]:
    """Login headers for each role. None has no login."""
    all_headers: dict[str | None, Headers] = {None: {}}
    for role in UserRole:
        create_user(f"{role}@example.com", role)
        all_headers[role.value] = get_auth_headers(client, f"{role}@example.com")
    return all_headers


@pytest.fixture
def hr_client(client: TestClient, headers: dict[str | None, Headers]) -> TestClient:
    """A second client that is always logged in as HR, to prepare the data."""
    return TestClient(app, headers=headers["hr"])


def schedule(hr_client: TestClient, email: str, days: int = 1) -> int:
    """Schedule an interview for application 1, and return its id."""
    response = hr_client.post(
        "/api/v1/applications/1/interviews",
        json={
            "round_name": "Technical round",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=days)).isoformat(),
            "interviewer_name": "Meera Joshi",
            "interviewer_email": email,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_every_route_is_in_the_access_table() -> None:
    routes = set()
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            routes.add(f"{method.upper()} {path}")

    assert routes == set(ACCESS)


@pytest.mark.parametrize("role", [None, "interviewer", "hr", "admin"])
def test_each_role_can_use_only_its_routes(
    client: TestClient,
    hr_client: TestClient,
    headers: dict[str | None, Headers],
    role: str | None,
) -> None:
    create_application_with_status(hr_client, "shortlisted")
    schedule(hr_client, INTERVIEWER)
    wrong_answers = []

    for route, allowed_roles in ACCESS.items():
        method, path = route.split(" ")
        for name in ("user_id", "job_id", "candidate_id", "application_id", "interview_id"):
            path = path.replace(f"{{{name}}}", "1")
        # An allowed request can still fail with 409 or 422, because the body is empty.
        body = None if method == "GET" else {}
        response = client.request(method, path, json=body, headers=headers[role])

        if role in allowed_roles:
            is_correct = response.status_code not in (401, 403, 404, 500)
        elif role is None:
            is_correct = response.status_code == 401
        else:
            is_correct = response.status_code == 403
        if not is_correct:
            wrong_answers.append((route, response.status_code))

    assert wrong_answers == []


@pytest.mark.parametrize("role", [None, "interviewer"])
def test_closed_jobs_are_hidden_from_people_outside_hr(
    client: TestClient,
    hr_client: TestClient,
    headers: dict[str | None, Headers],
    role: str | None,
) -> None:
    open_job = create_job(hr_client)
    closed_job = create_job(hr_client)
    hr_client.post(f"/api/v1/jobs/{closed_job['id']}/close")

    jobs = client.get("/api/v1/jobs", headers=headers[role]).json()
    closed_only = client.get("/api/v1/jobs?status=closed", headers=headers[role]).json()

    assert ([job["id"] for job in jobs["items"]], jobs["total"]) == ([open_job["id"]], 1)
    assert (closed_only["items"], closed_only["total"]) == ([], 0)
    assert client.get("/api/v1/jobs/1", headers=headers[role]).status_code == 200
    assert_error(client.get("/api/v1/jobs/2", headers=headers[role]), 404, "JOB_NOT_FOUND")
    assert hr_client.get("/api/v1/jobs").json()["total"] == 2
    assert hr_client.get("/api/v1/jobs/2").status_code == 200


def test_bad_token_on_a_public_api_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/jobs", headers={"Authorization": "Bearer wrong"})

    assert_error(response, 401, "INVALID_TOKEN")


def test_candidate_applies_without_login(client: TestClient, hr_client: TestClient) -> None:
    create_job(hr_client)

    response = client.post("/api/v1/jobs/1/apply", json=build_candidate_data())

    assert response.status_code == 201


def test_interviewer_sees_only_own_interviews(
    client: TestClient, hr_client: TestClient, headers: dict[str | None, Headers]
) -> None:
    create_application_with_status(hr_client, "shortlisted")
    first_id = schedule(hr_client, INTERVIEWER, days=1)
    other_id = schedule(hr_client, OTHER_INTERVIEWER, days=2)
    last_id = schedule(hr_client, INTERVIEWER.upper(), days=3)
    hr_client.post(f"{INTERVIEWS_URL}/{last_id}/cancel")
    client.headers.update(headers["interviewer"])

    page = client.get(f"{INTERVIEWS_URL}/mine").json()
    second_page = client.get(f"{INTERVIEWS_URL}/mine?page=2&limit=1").json()
    cancelled = client.get(f"{INTERVIEWS_URL}/mine?status=cancelled").json()

    assert ([item["id"] for item in page["items"]], page["total"]) == ([last_id, first_id], 2)
    assert [item["id"] for item in second_page["items"]] == [first_id]
    assert [item["id"] for item in cancelled["items"]] == [last_id]
    assert client.get(f"{INTERVIEWS_URL}/{first_id}").status_code == 200
    assert_error(client.get(f"{INTERVIEWS_URL}/{other_id}"), 404, "INTERVIEW_NOT_FOUND")
    assert hr_client.get(f"{INTERVIEWS_URL}/mine").json()["total"] == 0


def test_interviewer_adds_feedback_only_to_own_interview(
    client: TestClient, hr_client: TestClient, headers: dict[str | None, Headers]
) -> None:
    create_application_with_status(hr_client, "shortlisted")
    own_id = schedule(hr_client, INTERVIEWER, days=1)
    other_id = schedule(hr_client, OTHER_INTERVIEWER, days=2)
    client.headers.update(headers["interviewer"])

    own_response = client.post(f"{INTERVIEWS_URL}/{own_id}/feedback", json=FEEDBACK)
    other_response = client.post(f"{INTERVIEWS_URL}/{other_id}/feedback", json=FEEDBACK)

    assert own_response.status_code == 200
    assert own_response.json()["status"] == "completed"
    assert_error(other_response, 404, "INTERVIEW_NOT_FOUND")
    other_interview = hr_client.get(f"{INTERVIEWS_URL}/{other_id}").json()
    assert (other_interview["status"], other_interview["feedback"]) == ("scheduled", None)


def test_interviewer_sees_application_only_with_own_interview(
    client: TestClient, hr_client: TestClient, headers: dict[str | None, Headers]
) -> None:
    create_application_with_status(hr_client, "shortlisted")
    url = "/api/v1/applications/1"
    client.headers.update(headers["interviewer"])
    assert_error(client.get(url), 404, "APPLICATION_NOT_FOUND")

    interview_id = schedule(hr_client, INTERVIEWER)
    assert client.get(url).status_code == 200

    # The interview now belongs to someone else.
    hr_client.patch(
        f"{INTERVIEWS_URL}/{interview_id}", json={"interviewer_email": OTHER_INTERVIEWER}
    )
    assert_error(client.get(url), 404, "APPLICATION_NOT_FOUND")


def test_cancelled_interview_does_not_show_the_application(
    client: TestClient, hr_client: TestClient, headers: dict[str | None, Headers]
) -> None:
    create_application_with_status(hr_client, "shortlisted")
    interview_id = schedule(hr_client, INTERVIEWER)
    hr_client.post(f"{INTERVIEWS_URL}/{interview_id}/cancel")

    response = client.get("/api/v1/applications/1", headers=headers["interviewer"])

    assert_error(response, 404, "APPLICATION_NOT_FOUND")


def test_temporary_password_must_be_changed_before_using_hr_apis(
    client: TestClient, headers: dict[str | None, Headers]
) -> None:
    create_user("new@example.com")
    client.post(
        "/api/v1/users/4/reset-password",
        json={"temporary_password": "temporary password 1"},
        headers=headers["admin"],
    )
    new_headers = get_auth_headers(client, "new@example.com", "temporary password 1")

    for url in ("/api/v1/candidates", f"{INTERVIEWS_URL}/mine"):
        assert_error(client.get(url, headers=new_headers), 403, "PASSWORD_CHANGE_REQUIRED")
