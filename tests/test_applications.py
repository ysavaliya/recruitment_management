"""Tests for applications."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.core.database import SessionLocal, engine
from app.main import app
from app.models.application import ApplicationHistory
from app.services import application_service
from tests.helpers import (
    build_candidate_data,
    create_candidate,
    create_job,
    get_error_fields,
)

pytestmark = pytest.mark.usefixtures("logged_in_as_hr")

APPLICATIONS_URL = "/api/v1/applications"


def apply(client: TestClient, job_id: int, **changes: Any) -> Any:
    return client.post(f"/api/v1/jobs/{job_id}/apply", json=build_candidate_data(**changes))


def create_application(client: TestClient, job_id: int, candidate_id: int) -> dict[str, Any]:
    response = client.post(APPLICATIONS_URL, json={"job_id": job_id, "candidate_id": candidate_id})
    assert response.status_code == 201
    return response.json()


def get_total(client: TestClient, resource: str) -> int:
    return client.get(f"/api/v1/{resource}").json()["total"]


def list_ids(client: TestClient, **params: Any) -> list[int]:
    response = client.get(APPLICATIONS_URL, params=params)
    assert response.status_code == 200
    return [application["id"] for application in response.json()["items"]]


def assert_conflict(response: Any, code: str) -> None:
    assert response.status_code == 409
    assert response.json()["error"]["code"] == code


def test_apply_creates_candidate_and_application(client: TestClient) -> None:
    job = create_job(client)

    response = apply(client, job["id"])

    assert response.status_code == 201
    application = client.get(f"{APPLICATIONS_URL}/1").json()
    assert application["job"] == job
    assert application["candidate"].items() >= build_candidate_data().items()
    assert application["status"] == "applied"
    assert application["resume_url"] == build_candidate_data()["resume_url"]


def test_apply_response_has_only_public_fields(client: TestClient) -> None:
    job = create_job(client)

    data = apply(client, job["id"]).json()

    assert data.pop("applied_at").endswith("Z")
    assert data == {"application_id": 1, "job_title": job["title"], "status": "applied"}


def test_apply_with_known_email_keeps_the_profile(client: TestClient) -> None:
    candidate = create_candidate(client, email="asha@example.com")
    job = create_job(client)

    response = apply(
        client,
        job["id"],
        email=" ASHA@example.com",
        name="Someone Else",
        phone="1112223334",
        resume_url="https://example.com/new.pdf",
    )

    assert response.status_code == 201
    application = client.get(f"{APPLICATIONS_URL}/1").json()
    assert application["candidate"] == candidate
    assert application["resume_url"] == "https://example.com/new.pdf"
    assert get_total(client, "candidates") == 1


def test_apply_requires_a_resume_link(client: TestClient) -> None:
    job = create_job(client)
    data = build_candidate_data()
    del data["resume_url"]

    missing_response = client.post(f"/api/v1/jobs/{job['id']}/apply", json=data)

    assert get_error_fields(missing_response) == ["resume_url"]
    assert get_error_fields(apply(client, job["id"], resume_url=None)) == ["resume_url"]
    assert get_error_fields(apply(client, job["id"], resume_url="wrong")) == ["resume_url"]


def test_apply_checks_candidate_details(client: TestClient) -> None:
    job = create_job(client)

    response = apply(client, job["id"], email="wrong", phone="12", status="selected")

    assert set(get_error_fields(response)) == {"email", "phone", "status"}
    assert get_total(client, "candidates") == 0


def test_apply_to_missing_job_returns_404(client: TestClient) -> None:
    response = apply(client, 999)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JOB_NOT_FOUND"


def test_closed_job_does_not_accept_applications(client: TestClient) -> None:
    job = create_job(client)
    candidate = create_candidate(client, email="known@example.com")
    client.post(f"/api/v1/jobs/{job['id']}/close")

    assert_conflict(apply(client, job["id"], email="new@example.com"), "JOB_CLOSED")
    assert_conflict(
        client.post(APPLICATIONS_URL, json={"job_id": job["id"], "candidate_id": candidate["id"]}),
        "JOB_CLOSED",
    )
    assert get_total(client, "candidates") == 1
    assert get_total(client, "applications") == 0


def test_cannot_apply_twice_for_same_job(client: TestClient) -> None:
    job = create_job(client)
    apply(client, job["id"])

    assert_conflict(apply(client, job["id"]), "DUPLICATE_APPLICATION")
    assert_conflict(
        client.post(APPLICATIONS_URL, json={"job_id": job["id"], "candidate_id": 1}),
        "DUPLICATE_APPLICATION",
    )
    assert get_total(client, "applications") == 1


def test_database_also_blocks_a_duplicate_application(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = create_job(client)
    apply(client, job["id"])
    monkeypatch.setattr(application_service, "has_applied", lambda *args: False)

    assert_conflict(apply(client, job["id"]), "DUPLICATE_APPLICATION")
    assert get_total(client, "applications") == 1


def test_same_candidate_can_apply_for_different_jobs(client: TestClient) -> None:
    first_job = create_job(client)
    second_job = create_job(client)

    assert apply(client, first_job["id"]).status_code == 201
    assert apply(client, second_job["id"]).status_code == 201
    assert get_total(client, "candidates") == 1


def test_apply_works_when_another_request_just_saved_the_email(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidate = create_candidate(client)
    job = create_job(client)
    find_candidate = application_service.get_candidate_by_email
    results = iter([None])

    # The first search finds nothing, as if the other request had not finished yet.
    def find_nothing_first(db: Any, email: str) -> Any:
        return next(results, find_candidate(db, email))

    monkeypatch.setattr(application_service, "get_candidate_by_email", find_nothing_first)

    assert apply(client, job["id"]).status_code == 201
    assert client.get(f"{APPLICATIONS_URL}/1").json()["candidate"] == candidate


def test_failed_apply_saves_nothing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    job = create_job(client)

    def fail(**values: Any) -> None:
        raise RuntimeError("history failed")

    monkeypatch.setattr(application_service, "ApplicationHistory", fail)

    response = apply(TestClient(app, raise_server_exceptions=False), job["id"])

    assert response.status_code == 500
    assert get_total(client, "candidates") == 0
    assert get_total(client, "applications") == 0


def test_new_applications_start_with_one_history_row(client: TestClient) -> None:
    job = create_job(client)
    candidate = create_candidate(client, email="hr@example.com")
    apply(client, job["id"])
    create_application(client, job["id"], candidate["id"])

    with SessionLocal() as db:
        rows = db.scalars(select(ApplicationHistory).order_by(ApplicationHistory.id)).all()

    assert [(row.application_id, row.from_status, row.to_status) for row in rows] == [
        (1, None, "applied"),
        (2, None, "applied"),
    ]


def test_hr_can_create_an_application(client: TestClient) -> None:
    job = create_job(client)
    candidate = create_candidate(client)

    response = client.post(
        APPLICATIONS_URL,
        json={
            "job_id": job["id"],
            "candidate_id": candidate["id"],
            "resume_url": "https://example.com/hr.pdf",
        },
    )

    application = response.json()
    assert response.status_code == 201
    assert application["job"] == job
    assert application["candidate"] == candidate
    assert application["status"] == "applied"
    assert application["resume_url"] == "https://example.com/hr.pdf"


def test_hr_application_resume_is_optional(client: TestClient) -> None:
    application = create_application(
        client, create_job(client)["id"], create_candidate(client)["id"]
    )

    assert application["resume_url"] is None


@pytest.mark.parametrize(
    ("changes", "code"),
    [({"job_id": 999}, "JOB_NOT_FOUND"), ({"candidate_id": 999}, "CANDIDATE_NOT_FOUND")],
)
def test_hr_application_needs_existing_records(
    client: TestClient, changes: dict[str, int], code: str
) -> None:
    ids = {"job_id": create_job(client)["id"], "candidate_id": create_candidate(client)["id"]}

    response = client.post(APPLICATIONS_URL, json=ids | changes)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == code


def test_hr_application_rejects_invalid_input(client: TestClient) -> None:
    response = client.post(APPLICATIONS_URL, json={"job_id": "x", "status": "selected"})

    assert set(get_error_fields(response)) == {"job_id", "candidate_id", "status"}


def test_missing_application_returns_404(client: TestClient) -> None:
    response = client.get(f"{APPLICATIONS_URL}/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "APPLICATION_NOT_FOUND"


def test_list_applications_shows_job_and_candidate(client: TestClient) -> None:
    job = create_job(client)
    apply(client, job["id"])

    data = client.get(APPLICATIONS_URL).json()

    assert (data["total"], data["page"], data["limit"]) == (1, 1, 20)
    assert data["items"][0]["job"] == {"id": 1, "title": job["title"]}
    assert data["items"][0]["candidate"] == {
        "id": 1,
        "name": "Asha Patel",
        "email": "asha@example.com",
    }


def test_list_applications_filters_and_pages(client: TestClient) -> None:
    first_job = create_job(client)
    second_job = create_job(client)
    apply(client, first_job["id"], email="a@example.com")
    apply(client, first_job["id"], email="b@example.com")
    apply(client, second_job["id"], email="a@example.com")

    assert list_ids(client) == [3, 2, 1]
    assert list_ids(client, page=2, limit=2) == [1]
    assert list_ids(client, job_id=first_job["id"]) == [2, 1]
    assert list_ids(client, candidate_id=1) == [3, 1]
    assert list_ids(client, job_id=first_job["id"], candidate_id=1) == [1]
    assert list_ids(client, status="applied") == [3, 2, 1]
    assert list_ids(client, status="selected") == []
    assert list_ids(client, job_id=999) == []


@pytest.mark.parametrize(
    ("param", "value"), [("status", "hired"), ("job_id", "x"), ("limit", 101), ("unknown", "x")]
)
def test_list_applications_rejects_invalid_query(
    client: TestClient, param: str, value: Any
) -> None:
    assert get_error_fields(client.get(APPLICATIONS_URL, params={param: value})) == [param]


def test_list_applications_does_not_run_a_query_per_row(client: TestClient) -> None:
    for number in range(3):
        apply(client, create_job(client)["id"], email=f"person{number}@example.com")
    queries = []

    def save_query(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", save_query)
    try:
        assert len(list_ids(client)) == 3
    finally:
        event.remove(engine, "before_cursor_execute", save_query)

    # One query loads the logged-in user, one counts the rows and one loads the page.
    assert len(queries) == 3
