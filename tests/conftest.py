"""Shared test setup."""

from collections.abc import Generator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import settings


def get_test_database_url() -> str:
    """Return the test database URL, or stop the tests if it is not safe to use."""
    if not settings.test_database_url:
        pytest.exit("Set TEST_DATABASE_URL in .env before running the tests.")

    database_name = make_url(settings.test_database_url).database or ""
    if not database_name.endswith("_test"):
        pytest.exit("The TEST_DATABASE_URL database name must end with _test.")

    return settings.test_database_url


# The engine is created when the app is imported, so switch the URL before that import.
settings.database_url = get_test_database_url()

from app.core import rate_limit  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole, UserStatus  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_tables(migrate_test_database: None) -> None:
    """Start every test with empty tables."""
    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


def clear_rate_limits() -> None:
    """Forget all counted requests, like a server restart does."""
    for value in vars(rate_limit).values():
        if isinstance(value, rate_limit.RateLimiter):
            value.request_times.clear()


@pytest.fixture(autouse=True)
def start_with_no_requests() -> None:
    clear_rate_limits()


@pytest.fixture
def client() -> Generator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def logged_in_as_hr(client: TestClient) -> None:
    """Make the client send an HR token. It skips the login API to keep the tests fast."""
    user = User(
        name="HR User",
        email="hr@example.com",
        password_hash="not used",
        role=UserRole.HR,
        status=UserStatus.ACTIVE,
    )
    with SessionLocal() as db:
        db.add(user)
        db.commit()
        token = create_access_token(user.id, user.token_version)
    client.headers["Authorization"] = f"Bearer {token}"
