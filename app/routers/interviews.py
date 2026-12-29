"""Endpoints for one interview. Scheduling and listing are in applications.py."""

from fastapi import APIRouter

from app.core.database import DbSession
from app.models.interview import Interview
from app.schemas.interview import InterviewFeedback, InterviewResponse, InterviewUpdate
from app.services import interview_service

router = APIRouter(prefix="/interviews", tags=["Interviews"])


@router.get("/{interview_id}", response_model=InterviewResponse)
def get_interview(interview_id: int, db: DbSession) -> Interview:
    return interview_service.get_interview_by_id(db, interview_id)


@router.patch("/{interview_id}", response_model=InterviewResponse)
def update_interview(interview_id: int, data: InterviewUpdate, db: DbSession) -> Interview:
    return interview_service.update_interview(db, interview_id, data)


@router.post("/{interview_id}/cancel", response_model=InterviewResponse)
def cancel_interview(interview_id: int, db: DbSession) -> Interview:
    return interview_service.cancel_interview(db, interview_id)


@router.post("/{interview_id}/feedback", response_model=InterviewResponse)
def add_feedback(interview_id: int, data: InterviewFeedback, db: DbSession) -> Interview:
    return interview_service.add_feedback(db, interview_id, data)
