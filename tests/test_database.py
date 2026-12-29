"""Tests for the database setup."""

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.database import SessionLocal


def test_tests_use_the_test_database() -> None:
    with SessionLocal() as db:
        database_name = db.scalar(text("SELECT current_database()"))

    assert database_name.endswith("_test")


def test_migrations_match_the_models() -> None:
    # Raises an error if a model changed without a new migration.
    command.check(Config("alembic.ini"))
