"""Application endpoints for HR. The public apply endpoint is in jobs.py."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.models.application import Application
from app.schemas.application import (
    ApplicationCreate,
    ApplicationListItem,
    ApplicationListQuery,
    ApplicationResponse,
)
from app.schemas.common import PaginatedResponse
from app.services import application_service

router = APIRouter(prefix="/applications", tags=["Applications"])


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(data: ApplicationCreate, db: DbSession) -> Application:
    return application_service.create_application(db, data)


@router.get("")
def list_applications(
    query: Annotated[ApplicationListQuery, Query()], db: DbSession
) -> PaginatedResponse[ApplicationListItem]:
    applications, total = application_service.list_applications(db, query)
    return PaginatedResponse(items=applications, total=total, page=query.page, limit=query.limit)


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(application_id: int, db: DbSession) -> Application:
    return application_service.get_application_by_id(db, application_id)
