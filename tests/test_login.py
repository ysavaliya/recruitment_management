"""Tests for login, tokens, logout and changing a password."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select, update

from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.models.user import RefreshToken, User, UserStatus
from tests.helpers import PASSWORD, create_user, get_error_fields, log_in

AUTH_URL = "/api/v1/auth"
EMAIL = "hr@example.com"


def get_me(client: TestClient, access_token: str) -> Any:
    return client.get(f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {access_token}"})


def refresh(client: TestClient, refresh_token: str) -> Any:
    return client.post(f"{AUTH_URL}/refresh", json={"refresh_token": refresh_token})


def change_password(client: TestClient, access_token: str, current: str, new: str) -> Any:
    return client.post(
        f"{AUTH_URL}/change-password",
        json={"current_password": current, "new_password": new},
        headers={"Authorization": f"Bearer {access_token}"},
    )


def assert_unauthorized(response: Any, code: str) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == code
    assert response.headers["www-authenticate"] == "Bearer"


def sign_token(secret: str | None = None, algorithm: str = "HS256", **changes: Any) -> str:
    payload = {"sub": "1", "version": 0, "exp": datetime.now(UTC) + timedelta(minutes=5)}
    payload = {key: value for key, value in (payload | changes).items() if value is not None}
    return jwt.encode(payload, secret or settings.jwt_secret_key.get_secret_value(), algorithm)


def test_login_returns_tokens_that_work(client: TestClient) -> None:
    create_user(EMAIL)

    response = client.post(
        f"{AUTH_URL}/login", json={"email": " HR@example.com", "password": PASSWORD}
    )

    tokens = response.json()
    assert response.status_code == 200
    assert (tokens["token_type"], tokens["expires_in"]) == ("bearer", 900)
    me = get_me(client, tokens["access_token"])
    assert me.status_code == 200
    assert (me.json()["email"], me.json()["role"]) == (EMAIL, "hr")
    assert "password_hash" not in me.json()
    assert "argon2" not in me.text


@pytest.mark.parametrize(
    ("email", "password", "status"),
    [
        (EMAIL, "wrong password", UserStatus.ACTIVE),
        ("unknown@example.com", PASSWORD, UserStatus.ACTIVE),
        (EMAIL, PASSWORD, UserStatus.PENDING),
        (EMAIL, PASSWORD, UserStatus.DISABLED),
    ],
)
def test_failed_logins_all_look_the_same(
    client: TestClient, email: str, password: str, status: UserStatus
) -> None:
    create_user(EMAIL, status=status)

    response = client.post(f"{AUTH_URL}/login", json={"email": email, "password": password})

    assert_unauthorized(response, "LOGIN_FAILED")
    assert response.json()["error"]["message"] == (
        "The email or password is wrong, or the account is not approved."
    )


def test_login_rejects_invalid_input(client: TestClient) -> None:
    response = client.post(f"{AUTH_URL}/login", json={"email": "wrong", "extra": 1})

    assert set(get_error_fields(response)) == {"email", "password", "extra"}


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("login", {"email": EMAIL, "password": "BROKEN"}, "password"),
        ("signup", {"name": "A", "email": EMAIL, "password": "BROKEN"}, "password"),
        ("refresh", {"refresh_token": "BROKEN"}, "refresh_token"),
        ("logout", {"refresh_token": "BROKEN"}, "refresh_token"),
    ],
)
def test_broken_unicode_returns_422(
    client: TestClient, path: str, body: dict[str, str], field: str
) -> None:
    content = json.dumps(body).replace("BROKEN", "\\ud800" * 12)

    response = client.post(
        f"{AUTH_URL}/{path}", content=content, headers={"Content-Type": "application/json"}
    )

    assert get_error_fields(response) == [field]


def test_request_without_token_returns_401(client: TestClient) -> None:
    assert_unauthorized(client.get(f"{AUTH_URL}/me"), "NOT_LOGGED_IN")
    response = client.get(f"{AUTH_URL}/me", headers={"Authorization": "Basic abc"})
    assert_unauthorized(response, "NOT_LOGGED_IN")


def test_a_correctly_signed_token_works(client: TestClient) -> None:
    create_user(EMAIL)

    assert get_me(client, sign_token()).status_code == 200


def test_bad_access_tokens_return_401(client: TestClient) -> None:
    create_user(EMAIL)
    bad_tokens = {
        "not a token": "abc",
        "expired": sign_token(exp=datetime.now(UTC) - timedelta(seconds=1)),
        "other secret": sign_token(secret="x" * 40),
        "other algorithm": sign_token(algorithm="HS512", secret="x" * 64),
        "not signed": jwt.encode({"sub": "1", "version": 0}, None, algorithm="none"),
        "no expiry": sign_token(exp=None),
        "old version": sign_token(version=-1),
        "unknown user": sign_token(sub="999"),
    }

    for token in bad_tokens.values():
        assert_unauthorized(get_me(client, token), "INVALID_TOKEN")


def test_disabled_user_is_blocked_immediately(client: TestClient) -> None:
    create_user(EMAIL)
    tokens = log_in(client, EMAIL)
    with SessionLocal() as db:
        db.execute(update(User).values(status=UserStatus.DISABLED))
        db.commit()

    assert_unauthorized(get_me(client, tokens["access_token"]), "INVALID_TOKEN")
    assert_unauthorized(refresh(client, tokens["refresh_token"]), "INVALID_TOKEN")


def test_refresh_returns_new_tokens(client: TestClient) -> None:
    create_user(EMAIL)
    old_tokens = log_in(client, EMAIL)

    response = refresh(client, old_tokens["refresh_token"])

    new_tokens = response.json()
    assert response.status_code == 200
    assert new_tokens["refresh_token"] != old_tokens["refresh_token"]
    assert get_me(client, new_tokens["access_token"]).status_code == 200
    assert refresh(client, new_tokens["refresh_token"]).status_code == 200


def test_using_a_refresh_token_twice_ends_all_sessions(client: TestClient) -> None:
    create_user(EMAIL)
    other_device = log_in(client, EMAIL)
    stolen = log_in(client, EMAIL)
    new_tokens = refresh(client, stolen["refresh_token"]).json()

    assert_unauthorized(refresh(client, stolen["refresh_token"]), "INVALID_TOKEN")

    for tokens in (new_tokens, other_device):
        assert_unauthorized(refresh(client, tokens["refresh_token"]), "INVALID_TOKEN")
        assert_unauthorized(get_me(client, tokens["access_token"]), "INVALID_TOKEN")
    assert log_in(client, EMAIL)


def test_sessions_of_other_users_are_not_ended(client: TestClient) -> None:
    create_user(EMAIL)
    create_user("other@example.com")
    other_tokens = log_in(client, "other@example.com")
    stolen = log_in(client, EMAIL)["refresh_token"]
    refresh(client, stolen)
    refresh(client, stolen)

    assert get_me(client, other_tokens["access_token"]).status_code == 200
    assert refresh(client, other_tokens["refresh_token"]).status_code == 200


def test_unknown_and_expired_refresh_tokens_return_401(client: TestClient) -> None:
    create_user(EMAIL)
    tokens = log_in(client, EMAIL)
    with SessionLocal() as db:
        db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))
        db.commit()

    assert_unauthorized(refresh(client, tokens["refresh_token"]), "INVALID_TOKEN")
    assert_unauthorized(refresh(client, "unknown"), "INVALID_TOKEN")


def test_login_removes_expired_refresh_tokens(client: TestClient) -> None:
    create_user(EMAIL)
    log_in(client, EMAIL)
    with SessionLocal() as db:
        db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))
        db.commit()

    log_in(client, EMAIL)

    with SessionLocal() as db:
        assert len(db.scalars(select(RefreshToken)).all()) == 1


def test_database_has_only_the_refresh_token_hash(client: TestClient) -> None:
    create_user(EMAIL)
    refresh_token = log_in(client, EMAIL)["refresh_token"]

    with SessionLocal() as db:
        saved_token = db.scalar(select(RefreshToken))

    assert saved_token.token_hash != refresh_token
    assert len(saved_token.token_hash) == 64


def test_logout_ends_only_this_session(client: TestClient) -> None:
    create_user(EMAIL)
    first = log_in(client, EMAIL)
    second = log_in(client, EMAIL)

    response = client.post(f"{AUTH_URL}/logout", json={"refresh_token": first["refresh_token"]})

    assert response.status_code == 204
    assert response.content == b""
    assert_unauthorized(refresh(client, first["refresh_token"]), "INVALID_TOKEN")
    assert refresh(client, second["refresh_token"]).status_code == 200


def test_logout_with_unknown_token_is_not_an_error(client: TestClient) -> None:
    response = client.post(f"{AUTH_URL}/logout", json={"refresh_token": "unknown"})

    assert response.status_code == 204


def test_change_password_ends_all_sessions(client: TestClient) -> None:
    create_user(EMAIL)
    tokens = log_in(client, EMAIL)

    response = change_password(client, tokens["access_token"], PASSWORD, "a brand new password")

    assert response.status_code == 204
    assert_unauthorized(get_me(client, tokens["access_token"]), "INVALID_TOKEN")
    assert_unauthorized(refresh(client, tokens["refresh_token"]), "INVALID_TOKEN")
    old_login = client.post(f"{AUTH_URL}/login", json={"email": EMAIL, "password": PASSWORD})
    assert_unauthorized(old_login, "LOGIN_FAILED")
    new_tokens = log_in(client, EMAIL, "a brand new password")

    # An old device trying its old token must not end the new session.
    refresh(client, tokens["refresh_token"])
    assert get_me(client, new_tokens["access_token"]).status_code == 200


def test_change_password_needs_the_current_password(client: TestClient) -> None:
    create_user(EMAIL)
    token = log_in(client, EMAIL)["access_token"]

    response = change_password(client, token, "wrong password", "a brand new password")

    assert_unauthorized(response, "WRONG_PASSWORD")
    assert get_me(client, token).status_code == 200


def test_change_password_needs_login(client: TestClient) -> None:
    response = client.post(
        f"{AUTH_URL}/change-password",
        json={"current_password": PASSWORD, "new_password": "a brand new password"},
    )

    assert_unauthorized(response, "NOT_LOGGED_IN")


@pytest.mark.parametrize(("new_password", "field"), [("short", "new_password"), (PASSWORD, "body")])
def test_change_password_rejects_invalid_new_password(
    client: TestClient, new_password: str, field: str
) -> None:
    create_user(EMAIL)
    token = log_in(client, EMAIL)["access_token"]

    response = change_password(client, token, PASSWORD, new_password)

    assert get_error_fields(response) == [field]
    assert new_password not in response.text


def test_app_does_not_start_with_a_weak_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "weak-secret")

    with pytest.raises(ValidationError) as error:
        Settings()

    assert "jwt_secret_key" in str(error.value)
    assert "weak-secret" not in str(error.value)
