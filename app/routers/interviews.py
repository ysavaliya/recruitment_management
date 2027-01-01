"""Interview endpoints. Scheduling is in applications.py."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.database import DbSession
from app.core.guards import HR_ONLY, CurrentUser
from app.models.interview import Interview
from app.schemas.common import PaginatedResponse
from app.schemas.interview import (
    InterviewFeedback,
    InterviewResponse,
    InterviewUpdate,
    MyInterviewListQuery,
)
from app.services import interview_service

router = APIRouter(prefix="/interviews", tags=["Interviews"])


# This must stay above /{interview_id}, or "mine" would be read as an id.
@router.get("/mine")
def list_my_interviews(
    query: Annotated[MyInterviewListQuery, Query()], user: CurrentUser, db: DbSession
) -> PaginatedResponse[InterviewResponse]:
    interviews, total = interview_service.list_my_interviews(db, user, query)
    return PaginatedResponse(items=interviews, total=total, page=query.page, limit=query.limit)


@router.get("/{interview_id}", response_model=InterviewResponse)
def get_interview(interview_id: int, user: CurrentUser, db: DbSession) -> Interview:
    return interview_service.get_interview_for_user(db, user, interview_id)


@router.patch("/{interview_id}", response_model=InterviewResponse, dependencies=HR_ONLY)
def update_interview(interview_id: int, data: InterviewUpdate, db: DbSession) -> Interview:
    return interview_service.update_interview(db, interview_id, data)


@router.post("/{interview_id}/cancel", response_model=InterviewResponse, dependencies=HR_ONLY)
def cancel_interview(interview_id: int, db: DbSession) -> Interview:
    return interview_service.cancel_interview(db, interview_id)


@router.post("/{interview_id}/feedback", response_model=InterviewResponse)
def add_feedback(
    interview_id: int, data: InterviewFeedback, user: CurrentUser, db: DbSession
) -> Interview:
    return interview_service.add_feedback(db, user, interview_id, data)
