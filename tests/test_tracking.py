"""Tests for tracking applications by job and by candidate."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core.database import engine
from tests.helpers import (
    CANDIDATES_URL,
    JOBS_URL,
    build_candidate_data,
    create_candidate,
    create_job,
    get_error_fields,
)

pytestmark = pytest.mark.usefixtures("logged_in_as_hr")


def apply(client: TestClient, job_id: int, email: str) -> int:
    response = client.post(f"{JOBS_URL}/{job_id}/apply", json=build_candidate_data(email=email))
    assert response.status_code == 201
    return response.json()["application_id"]


def change_status(client: TestClient, application_id: int, *statuses: str) -> None:
    for status in statuses:
        response = client.patch(
            f"/api/v1/applications/{application_id}/status", json={"status": status}
        )
        assert response.status_code == 200


def get_ids(applications: list[dict[str, Any]]) -> list[int]:
    return [application["id"] for application in applications]


def test_job_applications_has_only_this_job(client: TestClient) -> None:
    job = create_job(client)
    other_job = create_job(client)
    first_id = apply(client, job["id"], "a@example.com")
    apply(client, other_job["id"], "a@example.com")
    second_id = apply(client, job["id"], "b@example.com")

    data = client.get(f"{JOBS_URL}/{job['id']}/applications").json()

    assert get_ids(data["items"]) == [second_id, first_id]
    assert (data["total"], data["page"], data["limit"]) == (2, 1, 20)
    assert data["items"][0]["job"] == {"id": job["id"], "title": job["title"]}
    assert data["items"][0]["candidate"]["email"] == "b@example.com"


def test_job_applications_filter_and_pages(client: TestClient) -> None:
    job = create_job(client)
    ids = [apply(client, job["id"], f"person{number}@example.com") for number in range(3)]
    change_status(client, ids[0], "rejected")
    url = f"{JOBS_URL}/{job['id']}/applications"

    rejected = client.get(url, params={"status": "rejected"}).json()
    second_page = client.get(url, params={"page": 2, "limit": 2}).json()

    assert (get_ids(rejected["items"]), rejected["total"]) == ([ids[0]], 1)
    assert (get_ids(second_page["items"]), second_page["total"]) == ([ids[0]], 3)


@pytest.mark.parametrize(
    ("param", "value"), [("status", "hired"), ("limit", 101), ("job_id", 1), ("unknown", "x")]
)
def test_job_applications_rejects_invalid_query(client: TestClient, param: str, value: Any) -> None:
    job = create_job(client)

    response = client.get(f"{JOBS_URL}/{job['id']}/applications", params={param: value})

    assert get_error_fields(response) == [param]


def test_job_summary_counts_every_status(client: TestClient) -> None:
    job = create_job(client)
    other_job = create_job(client)
    ids = [apply(client, job["id"], f"person{number}@example.com") for number in range(4)]
    apply(client, other_job["id"], "person0@example.com")
    change_status(client, ids[0], "under_review", "shortlisted", "selected")
    change_status(client, ids[1], "rejected")

    response = client.get(f"{JOBS_URL}/{job['id']}/summary")

    assert response.status_code == 200
    assert response.json() == {
        "job_id": job["id"],
        "total": 4,
        "by_status": {
            "applied": 2,
            "under_review": 0,
            "shortlisted": 0,
            "rejected": 1,
            "selected": 1,
        },
    }


def test_job_summary_shows_zeros_without_applications(client: TestClient) -> None:
    job = create_job(client)

    summary = client.get(f"{JOBS_URL}/{job['id']}/summary").json()

    assert summary["total"] == 0
    assert set(summary["by_status"].values()) == {0}
    assert len(summary["by_status"]) == 5


def test_closed_job_can_still_be_tracked(client: TestClient) -> None:
    job = create_job(client)
    apply(client, job["id"], "a@example.com")
    client.post(f"{JOBS_URL}/{job['id']}/close")

    assert client.get(f"{JOBS_URL}/{job['id']}/applications").json()["total"] == 1
    assert client.get(f"{JOBS_URL}/{job['id']}/summary").json()["total"] == 1


def test_candidate_applications_has_only_this_candidate(client: TestClient) -> None:
    first_job = create_job(client, title="Backend Developer")
    second_job = create_job(client, title="Data Engineer")
    first_id = apply(client, first_job["id"], "a@example.com")
    apply(client, first_job["id"], "b@example.com")
    second_id = apply(client, second_job["id"], "a@example.com")

    response = client.get(f"{CANDIDATES_URL}/1/applications")

    assert response.status_code == 200
    assert get_ids(response.json()) == [second_id, first_id]
    assert [item["job"]["title"] for item in response.json()] == [
        "Data Engineer",
        "Backend Developer",
    ]


def test_candidate_without_applications_gets_an_empty_list(client: TestClient) -> None:
    candidate = create_candidate(client)

    assert client.get(f"{CANDIDATES_URL}/{candidate['id']}/applications").json() == []


@pytest.mark.parametrize(
    ("url", "code"),
    [
        (f"{JOBS_URL}/999/applications", "JOB_NOT_FOUND"),
        (f"{JOBS_URL}/999/summary", "JOB_NOT_FOUND"),
        (f"{CANDIDATES_URL}/999/applications", "CANDIDATE_NOT_FOUND"),
    ],
)
def test_missing_record_returns_404(client: TestClient, url: str, code: str) -> None:
    response = client.get(url)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == code


def test_candidate_applications_does_not_run_a_query_per_row(client: TestClient) -> None:
    for _ in range(3):
        apply(client, create_job(client)["id"], "a@example.com")
    queries = []

    def save_query(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", save_query)
    try:
        assert len(client.get(f"{CANDIDATES_URL}/1/applications").json()) == 3
    finally:
        event.remove(engine, "before_cursor_execute", save_query)

    # One query loads the logged-in user, one finds the candidate and one loads the applications.
    assert len(queries) == 3
