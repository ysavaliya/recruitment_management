"""Tests for interviews."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_application_with_status, get_error_fields

pytestmark = pytest.mark.usefixtures("logged_in_as_hr")

INTERVIEWS_URL = "/api/v1/interviews"


def get_time(days: int) -> str:
    time = datetime.now(UTC).replace(microsecond=0) + timedelta(days=days)
    return time.isoformat().replace("+00:00", "Z")


def build_interview_data(**changes: Any) -> dict[str, Any]:
    data = {
        "round_name": "Technical round",
        "scheduled_at": get_time(days=2),
        "duration_minutes": 45,
        "interviewer_name": "Meera Joshi",
        "interviewer_email": "meera@example.com",
    }
    return data | changes


def schedule(client: TestClient, application_id: int, **changes: Any) -> Any:
    return client.post(
        f"/api/v1/applications/{application_id}/interviews", json=build_interview_data(**changes)
    )


def create_interview(client: TestClient) -> dict[str, Any]:
    application_id = create_application_with_status(client, "shortlisted")
    response = schedule(client, application_id)
    assert response.status_code == 201
    return response.json()


def finish_interview(client: TestClient, interview_id: int, status: str) -> None:
    url = f"{INTERVIEWS_URL}/{interview_id}"
    if status == "completed":
        response = client.post(f"{url}/feedback", json={"feedback": "Good"})
    else:
        response = client.post(f"{url}/cancel")
    assert response.json()["status"] == status


def test_schedule_interview_for_shortlisted_application(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    data = build_interview_data()

    response = schedule(client, application_id, **data)

    interview = response.json()
    assert response.status_code == 201
    assert interview.items() >= data.items()
    assert interview["application_id"] == 1
    assert interview["status"] == "scheduled"
    assert interview["feedback"] is None
    assert client.get(f"{INTERVIEWS_URL}/{interview['id']}").json() == interview


@pytest.mark.parametrize("status", ["applied", "under_review", "rejected", "selected"])
def test_interview_needs_a_shortlisted_application(client: TestClient, status: str) -> None:
    application_id = create_application_with_status(client, status)

    response = schedule(client, application_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "APPLICATION_NOT_SHORTLISTED"
    assert client.get(f"/api/v1/applications/{application_id}/interviews").json() == []


def test_interview_time_is_saved_in_utc(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")

    response = schedule(client, application_id, scheduled_at="2090-01-15T10:00:00+05:30")

    assert response.json()["scheduled_at"] == "2090-01-15T04:30:00Z"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("round_name", " "),
        ("round_name", "a" * 101),
        ("scheduled_at", "2090-01-15T10:00:00"),
        ("scheduled_at", "2020-01-15T10:00:00Z"),
        ("scheduled_at", "tomorrow"),
        ("scheduled_at", "9999-12-31T23:59:00Z"),
        ("scheduled_at", "9999-12-31T22:00:00-12:00"),
        ("duration_minutes", 4),
        ("duration_minutes", 481),
        ("duration_minutes", "long"),
        ("interviewer_name", ""),
        ("interviewer_email", "wrong"),
        ("status", "completed"),
        ("feedback", "Good"),
    ],
)
def test_schedule_interview_rejects_invalid_field(
    client: TestClient, field: str, value: Any
) -> None:
    application_id = create_application_with_status(client, "shortlisted")

    assert get_error_fields(schedule(client, application_id, **{field: value})) == [field]


def test_schedule_interview_requires_every_field(client: TestClient) -> None:
    response = client.post("/api/v1/applications/1/interviews", json={})

    required_fields = set(build_interview_data()) - {"duration_minutes"}
    assert set(get_error_fields(response)) == required_fields


def test_interview_is_60_minutes_by_default(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    data = build_interview_data()
    del data["duration_minutes"]

    response = client.post(f"/api/v1/applications/{application_id}/interviews", json=data)

    assert response.json()["duration_minutes"] == 60


def test_missing_application_returns_404(client: TestClient) -> None:
    for response in (schedule(client, 999), client.get("/api/v1/applications/999/interviews")):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "APPLICATION_NOT_FOUND"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/999", None),
        ("PATCH", "/999", {"round_name": "HR round"}),
        ("POST", "/999/cancel", None),
        ("POST", "/999/feedback", {"feedback": "Good"}),
    ],
)
def test_missing_interview_returns_404(
    client: TestClient, method: str, path: str, body: dict[str, str] | None
) -> None:
    response = client.request(method, INTERVIEWS_URL + path, json=body)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INTERVIEW_NOT_FOUND"


def test_list_has_only_this_applications_interviews_earliest_first(client: TestClient) -> None:
    first_id = create_application_with_status(client, "shortlisted")
    second_id = create_application_with_status(client, "shortlisted")
    schedule(client, first_id, round_name="HR round", scheduled_at=get_time(days=5))
    schedule(client, first_id, round_name="Technical round", scheduled_at=get_time(days=1))
    schedule(client, second_id, round_name="Other")

    interviews = client.get(f"/api/v1/applications/{first_id}/interviews").json()

    assert [item["round_name"] for item in interviews] == ["Technical round", "HR round"]


def test_reschedule_changes_only_sent_fields(client: TestClient) -> None:
    interview = create_interview(client)
    new_time = get_time(days=9)

    response = client.patch(f"{INTERVIEWS_URL}/{interview['id']}", json={"scheduled_at": new_time})

    assert response.status_code == 200
    assert response.json() == interview | {
        "scheduled_at": new_time,
        "updated_at": response.json()["updated_at"],
    }


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "body"),
        ({"scheduled_at": None}, "scheduled_at"),
        ({"scheduled_at": "2020-01-15T10:00:00Z"}, "scheduled_at"),
        ({"duration_minutes": None}, "duration_minutes"),
        ({"round_name": ""}, "round_name"),
        ({"status": "cancelled"}, "status"),
        ({"feedback": "Good"}, "feedback"),
    ],
)
def test_update_interview_rejects_invalid_body(
    client: TestClient, body: dict[str, Any], field: str
) -> None:
    interview = create_interview(client)

    response = client.patch(f"{INTERVIEWS_URL}/{interview['id']}", json=body)

    assert get_error_fields(response) == [field]


def test_cancel_interview_keeps_the_record(client: TestClient) -> None:
    interview = create_interview(client)

    response = client.post(f"{INTERVIEWS_URL}/{interview['id']}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert client.get(f"{INTERVIEWS_URL}/{interview['id']}").json() == response.json()


def test_feedback_completes_interview_but_not_the_application(client: TestClient) -> None:
    interview = create_interview(client)

    response = client.post(
        f"{INTERVIEWS_URL}/{interview['id']}/feedback", json={"feedback": "  Strong in SQL.  "}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["feedback"] == "Strong in SQL."
    assert client.get("/api/v1/applications/1").json()["status"] == "shortlisted"


@pytest.mark.parametrize("body", [{}, {"feedback": " "}, {"feedback": "a" * 5001}])
def test_feedback_rejects_invalid_text(client: TestClient, body: dict[str, str]) -> None:
    interview = create_interview(client)

    response = client.post(f"{INTERVIEWS_URL}/{interview['id']}/feedback", json=body)

    assert get_error_fields(response) == ["feedback"]


@pytest.mark.parametrize("status", ["completed", "cancelled"])
def test_finished_interview_cannot_change(client: TestClient, status: str) -> None:
    interview = create_interview(client)
    url = f"{INTERVIEWS_URL}/{interview['id']}"
    finish_interview(client, interview["id"], status)
    finished_interview = client.get(url).json()

    responses = [
        client.patch(url, json={"round_name": "HR round"}),
        client.post(f"{url}/cancel"),
        client.post(f"{url}/feedback", json={"feedback": "Changed"}),
    ]

    for response in responses:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "INTERVIEW_NOT_SCHEDULED"
        assert response.json()["error"]["message"] == f"This interview is already {status}."
    assert client.get(url).json() == finished_interview


@pytest.mark.parametrize("final_status", ["rejected", "selected"])
def test_final_application_status_cancels_only_its_scheduled_interviews(
    client: TestClient, final_status: str
) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    other_id = create_application_with_status(client, "shortlisted")
    completed = schedule(client, application_id, scheduled_at=get_time(days=1)).json()
    scheduled = schedule(client, application_id, scheduled_at=get_time(days=2)).json()
    other = schedule(client, other_id, scheduled_at=get_time(days=3)).json()
    finish_interview(client, completed["id"], "completed")

    client.patch(f"/api/v1/applications/{application_id}/status", json={"status": final_status})

    def get_status(interview: dict[str, Any]) -> str:
        return client.get(f"{INTERVIEWS_URL}/{interview['id']}").json()["status"]

    assert get_status(completed) == "completed"
    assert get_status(scheduled) == "cancelled"
    assert get_status(other) == "scheduled"


TIME = "2090-01-15T10:00:00Z"
OTHER_TIME = "2090-01-15T11:00:00Z"
MEERA = "meera@example.com"
JOHN = "john@example.com"


def assert_conflict(response: Any, code: str) -> None:
    assert response.status_code == 409
    assert response.json()["error"]["code"] == code


def create_two_applications(client: TestClient, same_candidate: bool = False) -> tuple[int, int]:
    second_email = "asha@example.com" if same_candidate else "ravi@example.com"
    return (
        create_application_with_status(client, "shortlisted", email="asha@example.com"),
        create_application_with_status(client, "shortlisted", email=second_email),
    )


def test_interviewer_cannot_have_two_interviews_at_same_time(client: TestClient) -> None:
    first_id, second_id = create_two_applications(client)
    schedule(client, first_id, scheduled_at=TIME, interviewer_email=MEERA)

    # The same moment and email, written in a different way.
    response = schedule(
        client,
        second_id,
        scheduled_at="2090-01-15T15:30:00+05:30",
        interviewer_email="MEERA@example.com",
    )

    assert_conflict(response, "INTERVIEWER_BUSY")


@pytest.mark.parametrize("same_application", [True, False])
def test_candidate_cannot_have_two_interviews_at_same_time(
    client: TestClient, same_application: bool
) -> None:
    first_id, second_id = create_two_applications(client, same_candidate=True)
    schedule(client, first_id, scheduled_at=TIME, interviewer_email=MEERA)

    response = schedule(
        client,
        first_id if same_application else second_id,
        scheduled_at=TIME,
        interviewer_email=JOHN,
    )

    assert_conflict(response, "CANDIDATE_BUSY")


def test_different_people_can_have_interviews_at_same_time(client: TestClient) -> None:
    first_id, second_id = create_two_applications(client)

    first = schedule(client, first_id, scheduled_at=TIME, interviewer_email=MEERA)
    second = schedule(client, second_id, scheduled_at=TIME, interviewer_email=JOHN)

    assert (first.status_code, second.status_code) == (201, 201)


@pytest.mark.parametrize("status", ["cancelled", "completed"])
def test_finished_interview_does_not_block_the_time(client: TestClient, status: str) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    interview = schedule(client, application_id, scheduled_at=TIME).json()
    finish_interview(client, interview["id"], status)

    assert schedule(client, application_id, scheduled_at=TIME).status_code == 201


def test_interviewer_can_be_changed_at_the_same_time(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    interview = schedule(client, application_id, scheduled_at=TIME, interviewer_email=MEERA).json()

    response = client.patch(
        f"{INTERVIEWS_URL}/{interview['id']}",
        json={"interviewer_name": "John Roy", "interviewer_email": JOHN},
    )

    assert response.status_code == 200
    assert response.json()["interviewer_email"] == JOHN
    assert response.json()["scheduled_at"] == TIME


def test_cannot_change_to_a_busy_interviewer(client: TestClient) -> None:
    first_id, second_id = create_two_applications(client)
    schedule(client, first_id, scheduled_at=TIME, interviewer_email=MEERA)
    interview = schedule(client, second_id, scheduled_at=TIME, interviewer_email=JOHN).json()
    url = f"{INTERVIEWS_URL}/{interview['id']}"

    assert_conflict(client.patch(url, json={"interviewer_email": MEERA}), "INTERVIEWER_BUSY")
    assert client.get(url).json() == interview


def test_cannot_reschedule_to_a_busy_time(client: TestClient) -> None:
    first_id, second_id = create_two_applications(client)
    schedule(client, first_id, scheduled_at=TIME, interviewer_email=MEERA)
    same_candidate = schedule(client, first_id, scheduled_at=OTHER_TIME, interviewer_email=JOHN)
    same_interviewer = schedule(client, second_id, scheduled_at=OTHER_TIME, interviewer_email=MEERA)

    for response, code in (
        (same_candidate, "CANDIDATE_BUSY"),
        (same_interviewer, "INTERVIEWER_BUSY"),
    ):
        url = f"{INTERVIEWS_URL}/{response.json()['id']}"
        assert_conflict(client.patch(url, json={"scheduled_at": TIME}), code)


# The existing interview is from 10:00 to 11:00.
@pytest.mark.parametrize(
    ("start", "minutes", "expected_status"),
    [
        ("09:30", 30, 201),
        ("09:30", 31, 409),
        ("09:00", 180, 409),
        ("10:15", 15, 409),
        ("10:59", 60, 409),
        ("11:00", 60, 201),
    ],
)
@pytest.mark.parametrize("busy_person", ["candidate", "interviewer"])
def test_overlapping_interviews_are_blocked(
    client: TestClient, busy_person: str, start: str, minutes: int, expected_status: int
) -> None:
    first_id, second_id = create_two_applications(client, busy_person == "candidate")
    schedule(client, first_id, scheduled_at=TIME, duration_minutes=60, interviewer_email=MEERA)

    response = schedule(
        client,
        second_id,
        scheduled_at=f"2090-01-15T{start}:00Z",
        duration_minutes=minutes,
        interviewer_email=JOHN if busy_person == "candidate" else MEERA,
    )

    assert response.status_code == expected_status
    if expected_status == 409:
        assert response.json()["error"]["code"] == f"{busy_person.upper()}_BUSY"


def test_interview_cannot_be_made_longer_into_the_next_one(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    interview = schedule(client, application_id, scheduled_at=TIME, duration_minutes=30).json()
    schedule(client, application_id, scheduled_at=OTHER_TIME)
    url = f"{INTERVIEWS_URL}/{interview['id']}"

    assert client.patch(url, json={"duration_minutes": 60}).status_code == 200
    assert_conflict(client.patch(url, json={"duration_minutes": 61}), "CANDIDATE_BUSY")
    assert client.get(url).json()["duration_minutes"] == 60


def test_interview_can_move_within_its_own_time(client: TestClient) -> None:
    application_id = create_application_with_status(client, "shortlisted")
    interview = schedule(client, application_id, scheduled_at=TIME).json()

    response = client.patch(
        f"{INTERVIEWS_URL}/{interview['id']}", json={"scheduled_at": "2090-01-15T10:15:00Z"}
    )

    assert response.status_code == 200
