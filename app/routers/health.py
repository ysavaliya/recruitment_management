"""Health check endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db, is_database_up

router = APIRouter(tags=["Health"])


@router.get("/health", responses={503: {"description": "Database is down"}})
def check_health(response: Response, db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    if not is_database_up(db):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "error", "database": "down"}

    return {"status": "ok", "database": "up"}
