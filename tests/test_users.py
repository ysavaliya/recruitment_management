"""Tests for user management by admins."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.errors import ForbiddenError
from app.models.user import User, UserRole, UserStatus
from app.schemas.user import UserUpdate
from app.services import user_service
from tests.helpers import PASSWORD, create_user, get_auth_headers, get_error_fields, log_in

USERS_URL = "/api/v1/users"
ME_URL = "/api/v1/auth/me"
ADMIN = "admin@example.com"
NEW_USER = "new@example.com"
TEMPORARY_PASSWORD = "temporary password 1"


@pytest.fixture
def admin_client(client: TestClient) -> TestClient:
    """A client that is logged in as the admin with id 1."""
    create_user(ADMIN, UserRole.ADMIN)
    client.headers.update(get_auth_headers(client, ADMIN))
    return client


def try_log_in(client: TestClient, email: str, password: str = PASSWORD) -> int:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return response.status_code


def get_emails(client: TestClient, **params: Any) -> list[str]:
    response = client.get(USERS_URL, params=params)
    assert response.status_code == 200
    return [user["email"] for user in response.json()["items"]]


def assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


ALL_USER_APIS = [
    ("GET", USERS_URL, None),
    ("GET", f"{USERS_URL}/1", None),
    ("PATCH", f"{USERS_URL}/1", {"role": "admin"}),
    ("POST", f"{USERS_URL}/1/reset-password", {"temporary_password": TEMPORARY_PASSWORD}),
]


@pytest.mark.parametrize(("method", "url", "body"), ALL_USER_APIS)
def test_user_apis_need_login(client: TestClient, method: str, url: str, body: Any) -> None:
    assert_error(client.request(method, url, json=body), 401, "NOT_LOGGED_IN")


@pytest.mark.parametrize("role", [UserRole.HR, UserRole.INTERVIEWER])
@pytest.mark.parametrize(("method", "url", "body"), ALL_USER_APIS)
def test_user_apis_are_only_for_admins(
    client: TestClient, role: UserRole, method: str, url: str, body: Any
) -> None:
    create_user("staff@example.com", role)
    headers = get_auth_headers(client, "staff@example.com")

    assert_error(client.request(method, url, json=body, headers=headers), 403, "NOT_ALLOWED")
    assert client.get(ME_URL, headers=headers).json()["role"] == role


def test_list_users_filters_and_pages(admin_client: TestClient) -> None:
    create_user("hr@example.com", UserRole.HR)
    create_user(NEW_USER, role=None, status=UserStatus.PENDING)

    assert get_emails(admin_client) == [NEW_USER, "hr@example.com", ADMIN]
    assert get_emails(admin_client, page=2, limit=2) == [ADMIN]
    assert get_emails(admin_client, status="pending") == [NEW_USER]
    assert get_emails(admin_client, role="hr") == ["hr@example.com"]
    assert get_emails(admin_client, search="NEW@") == [NEW_USER]
    assert get_emails(admin_client, search="test user", role="admin") == [ADMIN]
    response = admin_client.get(USERS_URL)
    assert response.json()["total"] == 3
    assert "password_hash" not in response.text


@pytest.mark.parametrize(("param", "value"), [("status", "x"), ("role", "x"), ("limit", 101)])
def test_list_users_rejects_invalid_query(admin_client: TestClient, param: str, value: Any) -> None:
    assert get_error_fields(admin_client.get(USERS_URL, params={param: value})) == [param]


def test_missing_user_returns_404(admin_client: TestClient) -> None:
    responses = [
        admin_client.get(f"{USERS_URL}/999"),
        admin_client.patch(f"{USERS_URL}/999", json={"role": "hr"}),
        admin_client.post(
            f"{USERS_URL}/999/reset-password", json={"temporary_password": TEMPORARY_PASSWORD}
        ),
    ]

    for response in responses:
        assert_error(response, 404, "USER_NOT_FOUND")


def test_approved_user_can_log_in(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER, role=None, status=UserStatus.PENDING)
    assert try_log_in(admin_client, NEW_USER) == 401

    response = admin_client.patch(
        f"{USERS_URL}/{user_id}", json={"role": "interviewer", "status": "active"}
    )

    assert response.status_code == 200
    assert (response.json()["role"], response.json()["status"]) == ("interviewer", "active")
    assert admin_client.get(f"{USERS_URL}/{user_id}").json() == response.json()
    assert try_log_in(admin_client, NEW_USER) == 200


def test_user_cannot_be_approved_without_a_role(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER, role=None, status=UserStatus.PENDING)

    response = admin_client.patch(f"{USERS_URL}/{user_id}", json={"status": "active"})

    assert_error(response, 409, "ROLE_REQUIRED")
    assert admin_client.get(f"{USERS_URL}/{user_id}").json()["status"] == "pending"


def test_disabled_user_is_logged_out_and_can_be_enabled_again(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER)
    tokens = log_in(admin_client, NEW_USER)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    url = f"{USERS_URL}/{user_id}"

    assert admin_client.patch(url, json={"status": "disabled"}).status_code == 200
    assert admin_client.get(ME_URL, headers=headers).status_code == 401
    assert try_log_in(admin_client, NEW_USER) == 401

    assert admin_client.patch(url, json={"status": "active"}).status_code == 200
    assert admin_client.get(ME_URL, headers=headers).status_code == 401
    refresh_response = admin_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh_response.status_code == 401
    assert try_log_in(admin_client, NEW_USER) == 200


def test_role_change_works_immediately(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER, UserRole.HR)
    headers = get_auth_headers(admin_client, NEW_USER)
    assert admin_client.get(USERS_URL, headers=headers).status_code == 403

    admin_client.patch(f"{USERS_URL}/{user_id}", json={"role": "admin"})

    assert admin_client.get(USERS_URL, headers=headers).status_code == 200


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "body"),
        ({"role": None}, "role"),
        ({"role": "owner"}, "role"),
        ({"status": "pending"}, "status"),
        ({"email": "x@example.com"}, "email"),
        ({"password_hash": "x"}, "password_hash"),
    ],
)
def test_update_user_rejects_invalid_body(
    admin_client: TestClient, body: dict[str, Any], field: str
) -> None:
    user_id = create_user(NEW_USER)

    assert get_error_fields(admin_client.patch(f"{USERS_URL}/{user_id}", json=body)) == [field]


def test_admin_cannot_change_own_account(admin_client: TestClient) -> None:
    responses = [
        admin_client.patch(f"{USERS_URL}/1", json={"role": "hr"}),
        admin_client.patch(f"{USERS_URL}/1", json={"status": "disabled"}),
        admin_client.post(
            f"{USERS_URL}/1/reset-password", json={"temporary_password": TEMPORARY_PASSWORD}
        ),
    ]

    for response in responses:
        assert_error(response, 409, "OWN_ACCOUNT")
    me = admin_client.get(ME_URL).json()
    assert (me["role"], me["status"]) == ("admin", "active")


def test_two_admins_cannot_disable_each_other(admin_client: TestClient) -> None:
    second_id = create_user(NEW_USER, UserRole.ADMIN)

    with SessionLocal() as db:
        # The second admin passed the guard just before the first admin disabled them.
        second_admin = db.get(User, second_id)
        admin_client.patch(f"{USERS_URL}/{second_id}", json={"status": "disabled"})
        with pytest.raises(ForbiddenError):
            user_service.update_user(db, second_admin, 1, UserUpdate(status="disabled"))

    assert admin_client.get(ME_URL).json()["status"] == "active"


def test_reset_password_gives_a_temporary_password(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER, UserRole.ADMIN)
    old_headers = get_auth_headers(admin_client, NEW_USER)

    response = admin_client.post(
        f"{USERS_URL}/{user_id}/reset-password", json={"temporary_password": TEMPORARY_PASSWORD}
    )

    assert response.status_code == 204
    assert admin_client.get(ME_URL, headers=old_headers).status_code == 401
    assert try_log_in(admin_client, NEW_USER) == 401

    # The temporary password works only for the account APIs, until it is changed.
    headers = get_auth_headers(admin_client, NEW_USER, TEMPORARY_PASSWORD)
    assert admin_client.get(ME_URL, headers=headers).json()["must_change_password"] is True
    assert_error(admin_client.get(USERS_URL, headers=headers), 403, "PASSWORD_CHANGE_REQUIRED")

    change_response = admin_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": TEMPORARY_PASSWORD, "new_password": "my own new password"},
        headers=headers,
    )
    assert change_response.status_code == 204
    headers = get_auth_headers(admin_client, NEW_USER, "my own new password")
    assert admin_client.get(ME_URL, headers=headers).json()["must_change_password"] is False
    assert admin_client.get(USERS_URL, headers=headers).status_code == 200


def test_reset_password_rejects_a_short_password(admin_client: TestClient) -> None:
    user_id = create_user(NEW_USER)

    response = admin_client.post(
        f"{USERS_URL}/{user_id}/reset-password", json={"temporary_password": "short"}
    )

    assert get_error_fields(response) == ["temporary_password"]
    assert try_log_in(admin_client, NEW_USER) == 200
