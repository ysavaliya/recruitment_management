"""Tests for changing the application status and its history."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import application_service
from tests.helpers import build_candidate_data, create_job, get_error_fields

APPLICATION_URL = "/api/v1/applications/1"

# The moves needed to bring a new application to each status.
STEPS_TO_STATUS = {
    "applied": [],
    "under_review": ["under_review"],
    "shortlisted": ["under_review", "shortlisted"],
    "rejected": ["rejected"],
    "selected": ["under_review", "shortlisted", "selected"],
}
ALLOWED_MOVES = {
    ("applied", "under_review"),
    ("applied", "rejected"),
    ("under_review", "shortlisted"),
    ("under_review", "rejected"),
    ("shortlisted", "selected"),
    ("shortlisted", "rejected"),
}
ALL_MOVES = [(old, new) for old in STEPS_TO_STATUS for new in STEPS_TO_STATUS]
BLOCKED_MOVES = [move for move in ALL_MOVES if move not in ALLOWED_MOVES]


def change_status(client: TestClient, status: str, **extra: Any) -> Any:
    return client.patch(f"{APPLICATION_URL}/status", json={"status": status, **extra})


def create_application_with_status(client: TestClient, status: str) -> None:
    job = create_job(client)
    client.post(f"/api/v1/jobs/{job['id']}/apply", json=build_candidate_data())
    for step in STEPS_TO_STATUS[status]:
        assert change_status(client, step).status_code == 200


def get_history(client: TestClient) -> list[dict[str, Any]]:
    response = client.get(f"{APPLICATION_URL}/history")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(("old_status", "new_status"), sorted(ALLOWED_MOVES))
def test_allowed_status_change(client: TestClient, old_status: str, new_status: str) -> None:
    create_application_with_status(client, old_status)

    response = change_status(client, new_status)

    assert response.status_code == 200
    assert response.json()["status"] == new_status
    assert client.get(APPLICATION_URL).json() == response.json()
    last_change = get_history(client)[-1]
    assert (last_change["from_status"], last_change["to_status"]) == (old_status, new_status)


@pytest.mark.parametrize(("old_status", "new_status"), BLOCKED_MOVES)
def test_blocked_status_change(client: TestClient, old_status: str, new_status: str) -> None:
    create_application_with_status(client, old_status)
    history = get_history(client)

    response = change_status(client, new_status)

    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "INVALID_STATUS_CHANGE",
        "message": f"An application cannot move from {old_status} to {new_status}.",
        "details": [],
    }
    assert client.get(APPLICATION_URL).json()["status"] == old_status
    assert get_history(client) == history


def test_history_shows_every_change_oldest_first(client: TestClient) -> None:
    create_application_with_status(client, "applied")
    change_status(client, "under_review", note="  Good profile  ")
    change_status(client, "rejected")

    history = get_history(client)

    assert [(row["from_status"], row["to_status"], row["note"]) for row in history] == [
        (None, "applied", None),
        ("applied", "under_review", "Good profile"),
        ("under_review", "rejected", None),
    ]
    assert all(row["created_at"].endswith("Z") for row in history)


def test_history_has_only_the_requested_application(client: TestClient) -> None:
    create_application_with_status(client, "under_review")
    job = create_job(client)
    client.post(f"/api/v1/jobs/{job['id']}/apply", json=build_candidate_data())

    assert len(get_history(client)) == 2
    assert len(client.get("/api/v1/applications/2/history").json()) == 1


def test_application_on_closed_job_can_move_forward(client: TestClient) -> None:
    create_application_with_status(client, "applied")
    client.post("/api/v1/jobs/1/close")

    assert change_status(client, "under_review").status_code == 200


def test_status_does_not_change_when_history_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_application_with_status(client, "applied")

    def fail(**values: Any) -> None:
        raise RuntimeError("history failed")

    monkeypatch.setattr(application_service, "ApplicationHistory", fail)

    response = change_status(TestClient(app, raise_server_exceptions=False), "under_review")

    assert response.status_code == 500
    assert client.get(APPLICATION_URL).json()["status"] == "applied"
    assert len(get_history(client)) == 1


def test_missing_application_returns_404(client: TestClient) -> None:
    for response in (change_status(client, "rejected"), client.get(f"{APPLICATION_URL}/history")):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "APPLICATION_NOT_FOUND"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "status"),
        ({"status": "hired"}, "status"),
        ({"status": None}, "status"),
        ({"status": "rejected", "note": "  "}, "note"),
        ({"status": "rejected", "note": "a" * 1001}, "note"),
        ({"status": "rejected", "unknown": 1}, "unknown"),
    ],
)
def test_change_status_rejects_invalid_body(
    client: TestClient, body: dict[str, Any], field: str
) -> None:
    create_application_with_status(client, "applied")

    assert get_error_fields(client.patch(f"{APPLICATION_URL}/status", json=body)) == [field]
