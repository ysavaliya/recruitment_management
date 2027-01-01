"""Database connection, session and the base class for all tables."""

import logging
from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)

# pool_pre_ping replaces dead connections, for example after PostgreSQL restarts.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    # Keeps saved values, such as password hashes, out of error messages and logs.
    hide_parameters=True,
    # Without the timezone option, PostgreSQL returns times in the server's local timezone.
    connect_args={"connect_timeout": 5, "options": "-c timezone=UTC"},
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every model extends this, so Alembic can find its table."""


def get_db() -> Generator[Session]:
    """Give one session to a request. Closing it also rolls back anything not committed."""
    with SessionLocal() as db:
        yield db


# Routes use this as a type to receive a session.
DbSession = Annotated[Session, Depends(get_db)]


def is_database_up(db: Session) -> bool:
    """Run a tiny query to check that the database answers."""
    try:
        db.execute(text("SELECT 1"))
    except OperationalError as error:
        logger.warning("Database check failed: %s", error)
        return False
    return True
