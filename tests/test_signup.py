"""Tests for signup and the create_admin script."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.user import User
from app.services import user_service
from scripts import create_admin
from tests.helpers import get_error_fields

SIGNUP_URL = "/api/v1/auth/signup"
PASSWORD = "correct horse battery"


def build_signup_data(**changes: Any) -> dict[str, Any]:
    return {"name": "Meera Joshi", "email": "meera@example.com", "password": PASSWORD} | changes


def get_users() -> list[User]:
    with SessionLocal() as db:
        return list(db.scalars(select(User).order_by(User.id)))


def answer_prompts(
    monkeypatch: pytest.MonkeyPatch, email: str, password: str, repeated_password: str
) -> None:
    answers = iter(["Owner", email])
    passwords = iter([password, repeated_password])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(create_admin, "getpass", lambda prompt: next(passwords))


def test_signup_creates_a_pending_user_without_role(client: TestClient) -> None:
    response = client.post(SIGNUP_URL, json=build_signup_data(email=" MEERA@example.com "))

    assert response.status_code == 202
    [user] = get_users()
    assert (user.name, user.email) == ("Meera Joshi", "meera@example.com")
    assert (user.status, user.role) == ("pending", None)
    assert user.must_change_password is False


def test_signup_saves_only_a_password_hash(client: TestClient) -> None:
    response = client.post(SIGNUP_URL, json=build_signup_data())

    [user] = get_users()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert PasswordHash.recommended().verify(PASSWORD, user.password_hash)
    assert PASSWORD not in response.text
    assert user.password_hash not in response.text


def test_password_spaces_are_not_removed(client: TestClient) -> None:
    client.post(SIGNUP_URL, json=build_signup_data(password=f" {PASSWORD} "))

    [user] = get_users()
    assert PasswordHash.recommended().verify(f" {PASSWORD} ", user.password_hash)


def test_signup_does_not_show_that_an_email_is_used(client: TestClient) -> None:
    first_response = client.post(SIGNUP_URL, json=build_signup_data())
    [first_user] = get_users()

    second_response = client.post(
        SIGNUP_URL, json=build_signup_data(name="Stranger", password="another password")
    )

    assert second_response.status_code == first_response.status_code
    assert second_response.json() == first_response.json()
    [user] = get_users()
    assert (user.name, user.password_hash) == (first_user.name, first_user.password_hash)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", " "),
        ("email", "wrong"),
        ("password", "a" * 11),
        ("password", "a" * 129),
        ("password", None),
        ("role", "admin"),
        ("status", "active"),
    ],
)
def test_signup_rejects_invalid_field(client: TestClient, field: str, value: Any) -> None:
    response = client.post(SIGNUP_URL, json=build_signup_data(**{field: value}))

    assert get_error_fields(response) == [field]
    assert get_users() == []


def test_signup_requires_every_field(client: TestClient) -> None:
    response = client.post(SIGNUP_URL, json={})

    assert set(get_error_fields(response)) == set(build_signup_data())


def test_password_and_hash_are_never_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, client: TestClient
) -> None:
    monkeypatch.setattr(user_service, "hash_password", lambda password: "secret-hash\x00")

    response = client.post(SIGNUP_URL, json=build_signup_data())

    assert response.status_code == 422
    for text in (PASSWORD, "secret-hash"):
        assert text not in caplog.text
        assert text not in response.text


def test_database_errors_do_not_contain_saved_values() -> None:
    user = {"name": None, "email": "meera@example.com", "password_hash": "secret-hash"}

    with SessionLocal() as db:
        db.add(User(**user, status="pending"))
        with pytest.raises(Exception) as error:
            db.flush()

    assert "[SQL parameters hidden" in str(error.value)


def test_create_admin_script_creates_an_active_admin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answer_prompts(monkeypatch, "Owner@example.com", PASSWORD, PASSWORD)

    create_admin.main()

    [user] = get_users()
    assert (user.email, user.role, user.status) == ("owner@example.com", "admin", "active")
    output = capsys.readouterr().out
    assert "Admin owner@example.com is ready." in output
    assert PASSWORD not in output


@pytest.mark.parametrize(
    ("email", "password", "repeated_password", "message"),
    [
        ("owner@example.com", PASSWORD, "something else", "do not match"),
        ("owner@example.com", "short", "short", "password:"),
        ("wrong", PASSWORD, PASSWORD, "email:"),
    ],
)
def test_create_admin_script_rejects_invalid_details(
    monkeypatch: pytest.MonkeyPatch,
    email: str,
    password: str,
    repeated_password: str,
    message: str,
) -> None:
    answer_prompts(monkeypatch, email, password, repeated_password)

    with pytest.raises(SystemExit, match=message):
        create_admin.main()

    assert get_users() == []


def test_create_admin_script_does_not_change_an_existing_user(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.post(SIGNUP_URL, json=build_signup_data())
    answer_prompts(monkeypatch, "meera@example.com", PASSWORD, PASSWORD)

    with pytest.raises(SystemExit, match="already exists"):
        create_admin.main()

    [user] = get_users()
    assert (user.role, user.status) == (None, "pending")
