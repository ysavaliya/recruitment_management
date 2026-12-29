"""Health check endpoint."""

from fastapi import APIRouter

from app.core.database import DbSession, is_database_up
from app.core.errors import ServiceUnavailableError

router = APIRouter(tags=["Health"])


@router.get("/health")
def check_health(db: DbSession) -> dict[str, str]:
    if not is_database_up(db):
        raise ServiceUnavailableError("DATABASE_UNAVAILABLE", "The database is not available.")

    return {"status": "ok", "database": "up"}
