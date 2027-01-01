"""One test for the whole recruitment process, from a new job to a selected candidate."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from tests.helpers import build_candidate_data, create_job

pytestmark = pytest.mark.usefixtures("logged_in_as_hr")


def test_full_recruitment_flow(client: TestClient) -> None:
    job = create_job(client)

    response = client.post(f"/api/v1/jobs/{job['id']}/apply", json=build_candidate_data())
    assert response.status_code == 201
    application_url = f"/api/v1/applications/{response.json()['application_id']}"

    for status in ("under_review", "shortlisted"):
        response = client.patch(f"{application_url}/status", json={"status": status})
        assert response.status_code == 200

    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    response = client.post(
        f"{application_url}/interviews",
        json={
            "round_name": "Technical round",
            "scheduled_at": scheduled_at.isoformat(),
            "interviewer_name": "Meera Joshi",
            "interviewer_email": "meera@example.com",
        },
    )
    assert response.status_code == 201
    interview_url = f"/api/v1/interviews/{response.json()['id']}"

    response = client.post(f"{interview_url}/feedback", json={"feedback": "Strong in Python."})
    assert response.status_code == 200

    response = client.patch(
        f"{application_url}/status", json={"status": "selected", "note": "Offer sent"}
    )
    assert response.status_code == 200

    assert client.get(application_url).json()["status"] == "selected"
    assert client.get(interview_url).json()["status"] == "completed"
    history = client.get(f"{application_url}/history").json()
    assert [row["to_status"] for row in history] == [
        "applied",
        "under_review",
        "shortlisted",
        "selected",
    ]
    summary = client.get(f"/api/v1/jobs/{job['id']}/summary").json()
    assert (summary["total"], summary["by_status"]["selected"]) == (1, 1)
