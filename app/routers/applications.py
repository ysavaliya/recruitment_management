"""Application endpoints. The public apply endpoint is in jobs.py."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.core.guards import HR_ONLY, CurrentUser
from app.models.application import Application, ApplicationHistory
from app.models.interview import Interview
from app.schemas.application import (
    ApplicationCreate,
    ApplicationHistoryResponse,
    ApplicationListItem,
    ApplicationListQuery,
    ApplicationResponse,
    ApplicationStatusUpdate,
)
from app.schemas.common import PaginatedResponse
from app.schemas.interview import InterviewCreate, InterviewResponse
from app.services import application_service, interview_service

router = APIRouter(prefix="/applications", tags=["Applications"])


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=HR_ONLY,
)
def create_application(data: ApplicationCreate, db: DbSession) -> Application:
    return application_service.create_application(db, data)


@router.get("", dependencies=HR_ONLY)
def list_applications(
    query: Annotated[ApplicationListQuery, Query()], db: DbSession
) -> PaginatedResponse[ApplicationListItem]:
    applications, total = application_service.list_applications(db, query)
    return PaginatedResponse(items=applications, total=total, page=query.page, limit=query.limit)


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(application_id: int, user: CurrentUser, db: DbSession) -> Application:
    return application_service.get_application_for_user(db, user, application_id)


@router.patch("/{application_id}/status", response_model=ApplicationResponse, dependencies=HR_ONLY)
def change_application_status(
    application_id: int, data: ApplicationStatusUpdate, db: DbSession
) -> Application:
    return application_service.change_application_status(db, application_id, data)


@router.get(
    "/{application_id}/history",
    response_model=list[ApplicationHistoryResponse],
    dependencies=HR_ONLY,
)
def get_application_history(application_id: int, db: DbSession) -> list[ApplicationHistory]:
    return application_service.get_application_history(db, application_id)


@router.post(
    "/{application_id}/interviews",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=HR_ONLY,
)
def schedule_interview(application_id: int, data: InterviewCreate, db: DbSession) -> Interview:
    return interview_service.schedule_interview(db, application_id, data)


@router.get(
    "/{application_id}/interviews", response_model=list[InterviewResponse], dependencies=HR_ONLY
)
def list_application_interviews(application_id: int, db: DbSession) -> list[Interview]:
    return interview_service.list_application_interviews(db, application_id)
