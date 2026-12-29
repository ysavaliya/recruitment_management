"""Database connection, session and the base class for all tables."""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)

# pool_pre_ping replaces dead connections, for example after PostgreSQL restarts.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every model extends this, so Alembic can find its table."""


def get_db() -> Generator[Session]:
    """Give one session to a request. Closing it also rolls back anything not committed."""
    with SessionLocal() as db:
        yield db


def is_database_up(db: Session) -> bool:
    """Run a tiny query to check that the database answers."""
    try:
        db.execute(text("SELECT 1"))
    except OperationalError as error:
        logger.warning("Database check failed: %s", error)
        return False
    return True
