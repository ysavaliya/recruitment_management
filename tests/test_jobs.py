"""Tests for job openings."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

JOBS_URL = "/api/v1/jobs"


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


def get_titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get(JOBS_URL, params=params)
    assert response.status_code == 200
    return [job["title"] for job in response.json()["items"]]


def get_error_fields(response: Any) -> list[str]:
    assert response.status_code == 422
    return [detail["field"] for detail in response.json()["error"]["details"]]


def test_create_job_returns_an_open_job(client: TestClient) -> None:
    job = create_job(client)

    assert job.items() >= build_job_data().items()
    assert job["status"] == "open"
    assert job["created_at"].endswith("Z")
    assert job["updated_at"].endswith("Z")
    assert client.get(f"{JOBS_URL}/{job['id']}").json() == job


def test_create_job_cleans_text_and_skills(client: TestClient) -> None:
    job = create_job(
        client,
        title="  Backend Developer  ",
        required_skills=[" Python ", "python", "", "  ", "SQL"],
    )

    assert job["title"] == "Backend Developer"
    assert job["required_skills"] == ["Python", "SQL"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "   "),
        ("title", "a" * 201),
        ("title", None),
        ("department", ""),
        ("location", "a" * 101),
        ("description", "a" * 5001),
        ("min_experience_years", -1),
        ("min_experience_years", 60.1),
        ("min_experience_years", 2.55),
        ("min_experience_years", "2+"),
        ("required_skills", "Python"),
        ("status", "closed"),
        ("unknown", "value"),
    ],
)
def test_create_job_rejects_invalid_field(client: TestClient, field: str, value: Any) -> None:
    response = client.post(JOBS_URL, json=build_job_data(**{field: value}))

    assert get_error_fields(response) == [field]


@pytest.mark.parametrize("field", list(build_job_data()))
def test_create_job_requires_every_field(client: TestClient, field: str) -> None:
    data = build_job_data()
    del data[field]

    assert get_error_fields(client.post(JOBS_URL, json=data)) == [field]


@pytest.mark.parametrize("years", [0, 0.1, 1.5, 2.3, 60])
def test_job_experience_can_have_one_decimal_place(client: TestClient, years: float) -> None:
    job = create_job(client, min_experience_years=years)

    assert job["min_experience_years"] == years


def test_text_that_postgres_cannot_store_returns_422(client: TestClient) -> None:
    response = client.post(JOBS_URL, json=build_job_data(title="bad\x00title"))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/999"), ("PATCH", "/999"), ("POST", "/999/close")]
)
def test_missing_job_returns_404(client: TestClient, method: str, path: str) -> None:
    body = {"title": "New title"} if method == "PATCH" else None

    response = client.request(method, JOBS_URL + path, json=body)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JOB_NOT_FOUND"


def test_job_id_must_be_a_number(client: TestClient) -> None:
    assert get_error_fields(client.get(f"{JOBS_URL}/abc")) == ["job_id"]


def test_list_jobs_is_empty_without_jobs(client: TestClient) -> None:
    response = client.get(JOBS_URL)

    assert response.json() == {"items": [], "total": 0, "page": 1, "limit": 20}


def test_list_jobs_returns_pages_newest_first(client: TestClient) -> None:
    for number in range(1, 6):
        create_job(client, title=f"Job {number}")

    assert get_titles(client, page=1, limit=2) == ["Job 5", "Job 4"]
    assert get_titles(client, page=2, limit=2) == ["Job 3", "Job 2"]
    assert get_titles(client, page=3, limit=2) == ["Job 1"]
    assert get_titles(client, page=4, limit=2) == []
    assert client.get(JOBS_URL, params={"limit": 2}).json()["total"] == 5


def test_list_jobs_filters(client: TestClient) -> None:
    create_job(client, title="Python Developer", department="Engineering", location="Pune")
    create_job(client, title="100% Remote Recruiter", department="HR", location="Remote")
    closed_job = create_job(client, title="Java Developer", department="Engineering")
    client.post(f"{JOBS_URL}/{closed_job['id']}/close")

    assert get_titles(client, status="closed") == ["Java Developer"]
    assert get_titles(client, department="engineering") == ["Java Developer", "Python Developer"]
    assert get_titles(client, location="PUNE") == ["Python Developer"]
    assert get_titles(client, search="developer") == ["Java Developer", "Python Developer"]
    assert get_titles(client, search="%") == ["100% Remote Recruiter"]
    assert get_titles(client, search="developer", status="open") == ["Python Developer"]
    assert len(get_titles(client, search="")) == 3
    assert client.get(JOBS_URL, params={"department": "HR"}).json()["total"] == 1


@pytest.mark.parametrize(
    ("param", "value"),
    [("page", 0), ("limit", 0), ("limit", 101), ("status", "paused"), ("unknown", "x")],
)
def test_list_jobs_rejects_invalid_query(client: TestClient, param: str, value: Any) -> None:
    assert get_error_fields(client.get(JOBS_URL, params={param: value})) == [param]


def test_update_job_changes_only_sent_fields(client: TestClient) -> None:
    job = create_job(client)

    response = client.patch(f"{JOBS_URL}/{job['id']}", json={"title": " Senior Developer "})

    updated_job = response.json()
    assert response.status_code == 200
    assert updated_job["updated_at"] > job["updated_at"]
    assert updated_job == job | {
        "title": "Senior Developer",
        "updated_at": updated_job["updated_at"],
    }
    assert client.get(f"{JOBS_URL}/{job['id']}").json() == updated_job


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "body"),
        ({"title": None}, "title"),
        ({"title": " "}, "title"),
        ({"min_experience_years": 61}, "min_experience_years"),
        ({"status": "closed"}, "status"),
    ],
)
def test_update_job_rejects_invalid_body(
    client: TestClient, body: dict[str, Any], field: str
) -> None:
    job = create_job(client)

    response = client.patch(f"{JOBS_URL}/{job['id']}", json=body)

    assert get_error_fields(response) == [field]


def test_custom_validation_message_is_clean(client: TestClient) -> None:
    job = create_job(client)

    response = client.patch(f"{JOBS_URL}/{job['id']}", json={"title": None})

    assert response.json()["error"]["details"] == [
        {"field": "title", "message": "This field cannot be null."}
    ]


def test_close_job_keeps_the_record(client: TestClient) -> None:
    job = create_job(client)

    response = client.post(f"{JOBS_URL}/{job['id']}/close")

    assert response.status_code == 200
    assert response.json()["status"] == "closed"
    assert client.get(f"{JOBS_URL}/{job['id']}").json()["status"] == "closed"


def test_closed_job_cannot_be_edited_or_closed_again(client: TestClient) -> None:
    job = create_job(client)
    client.post(f"{JOBS_URL}/{job['id']}/close")

    edit_response = client.patch(f"{JOBS_URL}/{job['id']}", json={"title": "New title"})
    close_response = client.post(f"{JOBS_URL}/{job['id']}/close")

    for response in (edit_response, close_response):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "JOB_CLOSED"
    assert client.get(f"{JOBS_URL}/{job['id']}").json()["title"] == job["title"]
