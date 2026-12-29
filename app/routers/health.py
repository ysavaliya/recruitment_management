"""Health check endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db, is_database_up
from app.core.errors import ServiceUnavailableError

router = APIRouter(tags=["Health"])


@router.get("/health")
def check_health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    if not is_database_up(db):
        raise ServiceUnavailableError("DATABASE_UNAVAILABLE", "The database is not available.")

    return {"status": "ok", "database": "up"}
