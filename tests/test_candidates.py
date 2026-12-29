"""Tests for candidates."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

CANDIDATES_URL = "/api/v1/candidates"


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


def get_names(client: TestClient, **params: Any) -> list[str]:
    response = client.get(CANDIDATES_URL, params=params)
    assert response.status_code == 200
    return [candidate["name"] for candidate in response.json()["items"]]


def get_error_fields(response: Any) -> list[str]:
    assert response.status_code == 422
    return [detail["field"] for detail in response.json()["error"]["details"]]


def test_create_candidate_returns_the_candidate(client: TestClient) -> None:
    candidate = create_candidate(client)

    assert candidate.items() >= build_candidate_data().items()
    assert client.get(f"{CANDIDATES_URL}/{candidate['id']}").json() == candidate


def test_create_candidate_cleans_values(client: TestClient) -> None:
    candidate = create_candidate(
        client,
        name="  Asha Patel ",
        email="  Asha@Example.COM ",
        phone=" +91 98765-43210 ",
        skills=["Python", " PYTHON ", ""],
    )

    assert candidate["name"] == "Asha Patel"
    assert candidate["email"] == "asha@example.com"
    assert candidate["phone"] == "+919876543210"
    assert candidate["skills"] == ["Python"]


def test_resume_fields_are_optional(client: TestClient) -> None:
    data = build_candidate_data()
    del data["resume_url"], data["resume_summary"]

    response = client.post(CANDIDATES_URL, json=data)

    assert response.status_code == 201
    assert response.json()["resume_url"] is None
    assert response.json()["resume_summary"] is None


@pytest.mark.parametrize(
    "field", ["name", "email", "phone", "education", "experience_years", "skills"]
)
def test_create_candidate_requires_field(client: TestClient, field: str) -> None:
    data = build_candidate_data()
    del data[field]

    assert get_error_fields(client.post(CANDIDATES_URL, json=data)) == [field]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", " "),
        ("name", "a" * 101),
        ("email", "not-an-email"),
        ("email", ""),
        ("phone", "123456"),
        ("phone", "1234567890123456"),
        ("phone", "98765abcde"),
        ("phone", "98+76543210"),
        ("education", "a" * 201),
        ("experience_years", -1),
        ("experience_years", 60.1),
        ("experience_years", 2.55),
        ("experience_years", "2+"),
        ("experience_years", "NaN"),
        ("resume_url", "not a link"),
        ("resume_url", "ftp://example.com/resume.pdf"),
        ("resume_summary", "a" * 2001),
        ("unknown", "value"),
    ],
)
def test_create_candidate_rejects_invalid_field(client: TestClient, field: str, value: Any) -> None:
    response = client.post(CANDIDATES_URL, json=build_candidate_data(**{field: value}))

    assert get_error_fields(response) == [field]


@pytest.mark.parametrize("years", [0, 0.1, 2.3, 2.5, 60])
def test_candidate_experience_can_have_one_decimal_place(client: TestClient, years: float) -> None:
    candidate = create_candidate(client, experience_years=years)

    assert candidate["experience_years"] == years


def test_two_candidates_cannot_have_the_same_email(client: TestClient) -> None:
    create_candidate(client, email="asha@example.com")

    response = client.post(CANDIDATES_URL, json=build_candidate_data(email=" ASHA@example.com"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_EMAIL"
    assert client.get(CANDIDATES_URL).json()["total"] == 1


@pytest.mark.parametrize("method", ["GET", "PATCH"])
def test_missing_candidate_returns_404(client: TestClient, method: str) -> None:
    body = {"name": "New name"} if method == "PATCH" else None

    response = client.request(method, f"{CANDIDATES_URL}/999", json=body)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CANDIDATE_NOT_FOUND"


def test_list_candidates_returns_pages_newest_first(client: TestClient) -> None:
    for number in range(1, 4):
        create_candidate(client, name=f"Person {number}", email=f"person{number}@example.com")

    assert get_names(client, page=1, limit=2) == ["Person 3", "Person 2"]
    assert get_names(client, page=2, limit=2) == ["Person 1"]
    assert client.get(CANDIDATES_URL, params={"limit": 2}).json()["total"] == 3


def test_search_matches_name_email_or_phone(client: TestClient) -> None:
    create_candidate(client, name="Asha Patel", email="asha@example.com", phone="+919876543210")
    create_candidate(client, name="Ravi Shah", email="r_shah@example.org", phone="5551234567")

    assert get_names(client, search="PATEL") == ["Asha Patel"]
    assert get_names(client, search="example.org") == ["Ravi Shah"]
    assert get_names(client, search="98765 432-10") == ["Asha Patel"]
    assert get_names(client, search="_") == ["Ravi Shah"]
    assert get_names(client, search="-") == []
    assert get_names(client, search="") == ["Ravi Shah", "Asha Patel"]


def test_filter_by_skill_and_experience(client: TestClient) -> None:
    create_candidate(client, name="Junior", email="a@example.com", experience_years=0)
    create_candidate(client, name="Senior", email="b@example.com", experience_years=8)
    create_candidate(
        client, name="Designer", email="c@example.com", experience_years=8, skills=["Figma"]
    )

    assert get_names(client, skill="python") == ["Senior", "Junior"]
    assert get_names(client, skill="pyth") == []
    assert get_names(client, min_experience=8) == ["Designer", "Senior"]
    assert get_names(client, min_experience=0) == ["Designer", "Senior", "Junior"]
    assert get_names(client, skill="python", min_experience=5) == ["Senior"]
    assert client.get(CANDIDATES_URL, params={"skill": "figma"}).json()["total"] == 1


def test_minimum_experience_filter_compares_decimals(client: TestClient) -> None:
    create_candidate(client, name="Two", email="a@example.com", experience_years=2.3)
    create_candidate(client, name="Ten", email="b@example.com", experience_years=10)

    assert get_names(client, min_experience=2) == ["Ten", "Two"]
    assert get_names(client, min_experience=2.3) == ["Ten", "Two"]
    assert get_names(client, min_experience=2.5) == ["Ten"]


@pytest.mark.parametrize(
    ("param", "value"),
    [("limit", 101), ("min_experience", -1), ("min_experience", "2+"), ("unknown", "x")],
)
def test_list_candidates_rejects_invalid_query(client: TestClient, param: str, value: Any) -> None:
    assert get_error_fields(client.get(CANDIDATES_URL, params={param: value})) == [param]


def test_update_candidate_changes_only_sent_fields(client: TestClient) -> None:
    candidate = create_candidate(client)

    response = client.patch(
        f"{CANDIDATES_URL}/{candidate['id']}",
        json={"phone": "98765 43210", "resume_url": "https://example.com/new.pdf"},
    )

    updated_candidate = response.json()
    assert response.status_code == 200
    assert updated_candidate == candidate | {
        "phone": "9876543210",
        "resume_url": "https://example.com/new.pdf",
        "updated_at": updated_candidate["updated_at"],
    }


def test_null_clears_the_resume_fields(client: TestClient) -> None:
    candidate = create_candidate(client)

    response = client.patch(
        f"{CANDIDATES_URL}/{candidate['id']}", json={"resume_url": None, "resume_summary": None}
    )

    assert response.status_code == 200
    assert response.json()["resume_url"] is None
    assert response.json()["resume_summary"] is None


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "body"),
        ({"name": None}, "name"),
        ({"email": None}, "email"),
        ({"phone": None}, "phone"),
        ({"education": None}, "education"),
        ({"experience_years": None}, "experience_years"),
        ({"skills": None}, "skills"),
        ({"email": "wrong"}, "email"),
        ({"unknown": 1}, "unknown"),
    ],
)
def test_update_candidate_rejects_invalid_body(
    client: TestClient, body: dict[str, Any], field: str
) -> None:
    candidate = create_candidate(client)

    response = client.patch(f"{CANDIDATES_URL}/{candidate['id']}", json=body)

    assert get_error_fields(response) == [field]


def test_update_cannot_use_another_candidates_email(client: TestClient) -> None:
    create_candidate(client, email="first@example.com")
    second = create_candidate(client, email="second@example.com")
    url = f"{CANDIDATES_URL}/{second['id']}"

    response = client.patch(url, json={"name": "Changed", "email": "FIRST@example.com"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_EMAIL"
    assert client.get(url).json() == second


def test_update_can_send_the_same_email_again(client: TestClient) -> None:
    candidate = create_candidate(client)

    response = client.patch(
        f"{CANDIDATES_URL}/{candidate['id']}", json={"email": candidate["email"]}
    )

    assert response.status_code == 200
