"""Tests for the database setup."""

from sqlalchemy import inspect, text

from app.core.database import SessionLocal, engine


def test_tests_use_the_test_database() -> None:
    with SessionLocal() as db:
        database_name = db.scalar(text("SELECT current_database()"))

    assert database_name.endswith("_test")


def test_migrations_run_on_the_test_database() -> None:
    assert inspect(engine).has_table("alembic_version")
