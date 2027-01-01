"""Tests for blocking login after wrong passwords, and for rate limits."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.core import rate_limit
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.errors import TooManyRequestsError
from app.core.rate_limit import RateLimiter
from app.main import app
from app.models.user import LoginAttempt, UserStatus
from tests.conftest import clear_rate_limits
from tests.helpers import PASSWORD, build_candidate_data, create_user, get_auth_headers

AUTH_URL = "/api/v1/auth"
EMAIL = "hr@example.com"


def try_log_in(client: TestClient, password: str = PASSWORD, email: str = EMAIL) -> Any:
    return client.post(f"{AUTH_URL}/login", json={"email": email, "password": password})


def fail_to_log_in(client: TestClient, times: int, email: str = EMAIL) -> None:
    for _ in range(times):
        assert try_log_in(client, "wrong password", email).status_code == 401


def move_attempts_to_the_past(minutes: int) -> None:
    """Make the saved failures and blocks older, instead of waiting."""
    time = timedelta(minutes=minutes)
    with SessionLocal() as db:
        db.execute(
            update(LoginAttempt).values(
                last_failed_at=LoginAttempt.last_failed_at - time,
                locked_until=LoginAttempt.locked_until - time,
            )
        )
        db.commit()


def assert_too_many(response: Any, code: str, max_seconds: int) -> None:
    assert response.status_code == 429
    assert response.json()["error"]["code"] == code
    assert 0 < int(response.headers["retry-after"]) <= max_seconds


def test_login_is_blocked_after_five_wrong_passwords(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=5)

    response = try_log_in(client)

    assert_too_many(response, "LOGIN_BLOCKED", 15 * 60)
    assert int(response.headers["retry-after"]) > 14 * 60


def test_four_wrong_passwords_do_not_block(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=4)

    assert try_log_in(client).status_code == 200


def test_unknown_and_unapproved_emails_are_blocked_in_the_same_way(client: TestClient) -> None:
    create_user("pending@example.com", role=None, status=UserStatus.PENDING)
    answers = []

    for email in ("unknown@example.com", "pending@example.com"):
        clear_rate_limits()
        for _ in range(5):
            assert try_log_in(client, email=email).status_code == 401
        response = try_log_in(client, email=email)
        assert_too_many(response, "LOGIN_BLOCKED", 15 * 60)
        answers.append(response.json())

    assert answers[0] == answers[1]


def test_block_is_only_for_one_email(client: TestClient) -> None:
    create_user(EMAIL)
    create_user("other@example.com")
    fail_to_log_in(client, times=5)

    assert try_log_in(client, email="other@example.com").status_code == 200


def test_email_case_does_not_avoid_the_block(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=5)

    assert try_log_in(client, email="HR@Example.com").status_code == 429


def test_block_ends_after_its_time(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=5)

    move_attempts_to_the_past(minutes=14)
    assert_too_many(try_log_in(client), "LOGIN_BLOCKED", 60)

    move_attempts_to_the_past(minutes=1)
    # The count starts again, so one more wrong password does not block.
    fail_to_log_in(client, times=1)
    assert try_log_in(client).status_code == 200


def test_trying_while_blocked_does_not_make_the_block_longer(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=5)
    with SessionLocal() as db:
        locked_until = db.scalar(select(LoginAttempt.locked_until))

    try_log_in(client, "wrong password")

    with SessionLocal() as db:
        assert db.scalar(select(LoginAttempt.locked_until)) == locked_until


def test_restart_does_not_remove_the_block(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=5)

    # A restart clears the memory and the database connections, but not the tables.
    clear_rate_limits()
    SessionLocal.kw["bind"].dispose()

    with TestClient(app) as new_client:
        assert_too_many(try_log_in(new_client), "LOGIN_BLOCKED", 15 * 60)


def test_wrong_current_passwords_count_too(client: TestClient) -> None:
    create_user(EMAIL)
    headers = get_auth_headers(client, EMAIL)
    url = f"{AUTH_URL}/change-password"
    wrong = {"current_password": "wrong password", "new_password": "a brand new password"}
    correct = wrong | {"current_password": PASSWORD}
    fail_to_log_in(client, times=2)

    for _ in range(3):
        assert client.post(url, json=wrong, headers=headers).status_code == 401

    response = client.post(url, json=correct, headers=headers)
    assert_too_many(response, "LOGIN_BLOCKED", 15 * 60)
    assert_too_many(try_log_in(client), "LOGIN_BLOCKED", 15 * 60)

    move_attempts_to_the_past(minutes=15)
    assert client.post(url, json=correct, headers=headers).status_code == 204
    assert try_log_in(client, "a brand new password").status_code == 200


def test_login_resets_the_count(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=4)
    assert try_log_in(client).status_code == 200

    fail_to_log_in(client, times=4)

    assert try_log_in(client).status_code == 200


def test_old_failures_stop_counting(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=4)
    move_attempts_to_the_past(minutes=15)

    fail_to_log_in(client, times=1)

    assert try_log_in(client).status_code == 200


def test_login_removes_only_old_rows_of_other_emails(client: TestClient) -> None:
    create_user(EMAIL)
    fail_to_log_in(client, times=1, email="old@example.com")
    move_attempts_to_the_past(minutes=15)
    fail_to_log_in(client, times=1, email="new@example.com")

    assert try_log_in(client).status_code == 200

    with SessionLocal() as db:
        assert list(db.scalars(select(LoginAttempt.email))) == ["new@example.com"]


@pytest.mark.parametrize(
    ("method", "url", "limit", "window"),
    [
        ("POST", f"{AUTH_URL}/login", settings.login_limit_per_minute, 60),
        ("POST", f"{AUTH_URL}/signup", settings.signup_limit_per_hour, 3600),
        ("POST", f"{AUTH_URL}/refresh", settings.refresh_limit_per_minute, 60),
        ("POST", "/api/v1/jobs/1/apply", settings.apply_limit_per_hour, 3600),
        ("GET", "/api/v1/jobs", settings.public_jobs_limit_per_minute, 60),
        ("GET", "/api/v1/jobs/1", settings.public_jobs_limit_per_minute, 60),
    ],
)
def test_public_apis_have_a_limit(
    client: TestClient, method: str, url: str, limit: int, window: int
) -> None:
    # Requests with invalid input count too.
    for _ in range(limit):
        assert client.request(method, url).status_code != 429

    assert_too_many(client.request(method, url), "TOO_MANY_REQUESTS", window)


def test_default_limits_match_the_plan() -> None:
    limits = {
        name: field.default
        for name, field in type(settings).model_fields.items()
        if "_limit_" in name
    }

    assert limits == {
        "login_limit_per_minute": 10,
        "signup_limit_per_hour": 5,
        "refresh_limit_per_minute": 30,
        "apply_limit_per_hour": 10,
        "public_jobs_limit_per_minute": 60,
        "user_limit_per_minute": 120,
    }


def test_limit_is_separate_for_each_ip_address(client: TestClient) -> None:
    for _ in range(settings.signup_limit_per_hour + 1):
        response = client.post(f"{AUTH_URL}/signup")
    assert response.status_code == 429

    other_client = TestClient(app, client=("203.0.113.7", 50000))

    assert other_client.post(f"{AUTH_URL}/signup").status_code == 422


def test_limited_apply_saves_nothing(client: TestClient) -> None:
    create_user(EMAIL)
    headers = get_auth_headers(client, EMAIL)
    for _ in range(settings.apply_limit_per_hour):
        client.post("/api/v1/jobs/1/apply")

    response = client.post("/api/v1/jobs/1/apply", json=build_candidate_data())

    assert response.status_code == 429
    assert client.get("/api/v1/candidates", headers=headers).json()["total"] == 0


def test_logged_in_users_have_their_own_limit(client: TestClient) -> None:
    create_user(EMAIL)
    create_user("other@example.com")
    headers = get_auth_headers(client, EMAIL)
    other_headers = get_auth_headers(client, "other@example.com")
    urls = (f"{AUTH_URL}/me", "/api/v1/jobs", "/api/v1/candidates")

    # All APIs share one limit, and public APIs count for the user instead of the IP address.
    for number in range(settings.user_limit_per_minute):
        response = client.get(urls[number % len(urls)], headers=headers)
        assert response.status_code == 200

    for url in urls:
        assert_too_many(client.get(url, headers=headers), "TOO_MANY_REQUESTS", 60)
        assert client.get(url, headers=other_headers).status_code == 200
    assert client.get("/api/v1/jobs").status_code == 200


def test_limiter_allows_requests_again_after_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit, "monotonic", lambda: now)
    limiter = RateLimiter(max_requests=2, window_seconds=60)
    limiter.check("a")
    now = 1030.0
    limiter.check("a")

    with pytest.raises(TooManyRequestsError) as error:
        limiter.check("a")
    assert error.value.headers == {"Retry-After": "30"}

    # Only the first request is older than one minute now.
    now = 1060.0
    limiter.check("a")
    with pytest.raises(TooManyRequestsError):
        limiter.check("a")


def test_limiter_forgets_old_callers(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit, "monotonic", lambda: now)
    limiter = RateLimiter(max_requests=2, window_seconds=60)
    limiter.check("old")
    now = 1050.0
    limiter.check("recent")

    now = 1070.0
    limiter.check("new")

    assert set(limiter.request_times) == {"recent", "new"}


def test_saved_block_time_is_fifteen_minutes(client: TestClient) -> None:
    fail_to_log_in(client, times=5, email="unknown@example.com")

    with SessionLocal() as db:
        attempt = db.scalar(select(LoginAttempt))

    assert attempt.failed_count == 5
    minutes_left = (attempt.locked_until - datetime.now(UTC)).total_seconds() / 60
    assert 14 < minutes_left <= 15
