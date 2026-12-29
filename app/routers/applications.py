"""Application endpoints for HR. The public apply endpoint is in jobs.py."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.models.application import Application, ApplicationHistory
from app.schemas.application import (
    ApplicationCreate,
    ApplicationHistoryResponse,
    ApplicationListItem,
    ApplicationListQuery,
    ApplicationResponse,
    ApplicationStatusUpdate,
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


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def change_application_status(
    application_id: int, data: ApplicationStatusUpdate, db: DbSession
) -> Application:
    return application_service.change_application_status(db, application_id, data)


@router.get("/{application_id}/history", response_model=list[ApplicationHistoryResponse])
def get_application_history(application_id: int, db: DbSession) -> list[ApplicationHistory]:
    return application_service.get_application_history(db, application_id)
