"""Business rules and database queries for interviews."""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models.application import Application, ApplicationStatus
from app.models.candidate import Candidate
from app.models.interview import Interview, InterviewStatus
from app.models.user import HR_ROLES, User
from app.schemas.interview import (
    InterviewCreate,
    InterviewFeedback,
    InterviewUpdate,
    MyInterviewListQuery,
)
from app.services.application_service import get_application_by_id


def lock_people(db: Session, candidate_id: int, interviewer_email: str) -> None:
    """Make requests for the same candidate or interviewer wait until this one is saved."""
    # Without this, two requests could both see a free time and both save.
    db.execute(select(Candidate.id).where(Candidate.id == candidate_id).with_for_update())
    # Interviewers have no table, so there is no row to lock. This locks the email itself.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(interviewer_email))))


def check_time_is_free(
    db: Session,
    candidate_id: int,
    interviewer_email: str,
    starts_at: datetime,
    duration_minutes: int,
    ignored_interview_id: int | None = None,
) -> None:
    """Raise a 409 error if the candidate or interviewer has an overlapping interview."""
    lock_people(db, candidate_id, interviewer_email)

    ends_at = starts_at + timedelta(minutes=duration_minutes)
    other_ends_at = Interview.scheduled_at + Interview.duration_minutes * timedelta(minutes=1)
    # Two interviews overlap when each one starts before the other ends.
    overlapping = select(Interview.id).where(
        Interview.status == InterviewStatus.SCHEDULED,
        Interview.scheduled_at < ends_at,
        other_ends_at > starts_at,
    )
    if ignored_interview_id is not None:
        overlapping = overlapping.where(Interview.id != ignored_interview_id)

    candidate_clash = overlapping.join(
        Application, Application.id == Interview.application_id
    ).where(Application.candidate_id == candidate_id)
    if db.scalar(candidate_clash.limit(1)) is not None:
        raise ConflictError(
            "CANDIDATE_BUSY", "This candidate already has an interview at this time."
        )

    interviewer_clash = overlapping.where(Interview.interviewer_email == interviewer_email)
    if db.scalar(interviewer_clash.limit(1)) is not None:
        raise ConflictError(
            "INTERVIEWER_BUSY", "This interviewer already has an interview at this time."
        )


def schedule_interview(db: Session, application_id: int, data: InterviewCreate) -> Interview:
    """Schedule an interview for a shortlisted application, if the time is free."""
    # The lock stops the application from being rejected while we add the interview.
    application = get_application_by_id(db, application_id, lock=True)
    if application.status != ApplicationStatus.SHORTLISTED:
        raise ConflictError(
            "APPLICATION_NOT_SHORTLISTED",
            "An interview can be scheduled only for a shortlisted application.",
        )

    check_time_is_free(
        db,
        application.candidate_id,
        data.interviewer_email,
        data.scheduled_at,
        data.duration_minutes,
    )
    interview = Interview(
        **data.model_dump(), application_id=application.id, status=InterviewStatus.SCHEDULED
    )
    db.add(interview)
    db.commit()
    return interview


def list_application_interviews(db: Session, application_id: int) -> list[Interview]:
    """Return all interviews of an application, earliest first."""
    application = get_application_by_id(db, application_id)
    interviews = db.scalars(
        select(Interview)
        .where(Interview.application_id == application.id)
        .order_by(Interview.scheduled_at, Interview.id)
    )
    return list(interviews)


def build_interview_not_found_error() -> NotFoundError:
    """Return the 404 error for a missing interview."""
    return NotFoundError("INTERVIEW_NOT_FOUND", "Interview not found.")


def get_interview_by_id(db: Session, interview_id: int, lock: bool = False) -> Interview:
    """Return the interview, or raise a 404 error. Use lock=True before changing it."""
    interview = db.get(Interview, interview_id, with_for_update=lock)
    if interview is None:
        raise build_interview_not_found_error()
    return interview


def get_interview_for_user(
    db: Session, user: User, interview_id: int, lock: bool = False
) -> Interview:
    """Return the interview. An interviewer gets a 404 error for other people's interviews."""
    interview = get_interview_by_id(db, interview_id, lock)
    if user.role not in HR_ROLES and interview.interviewer_email != user.email:
        raise build_interview_not_found_error()
    return interview


def list_my_interviews(
    db: Session, user: User, query: MyInterviewListQuery
) -> tuple[list[Interview], int]:
    """Return one page of the user's own interviews, latest first, and the total number."""
    filters = [Interview.interviewer_email == user.email]
    if query.status:
        filters.append(Interview.status == query.status)
    total = db.scalar(select(func.count()).select_from(Interview).where(*filters))
    interviews = db.scalars(
        select(Interview)
        .where(*filters)
        .order_by(Interview.scheduled_at.desc(), Interview.id.desc())
        .offset((query.page - 1) * query.limit)
        .limit(query.limit)
    )
    return list(interviews), total


def check_is_scheduled(interview: Interview) -> None:
    """Raise a 409 error for completed and cancelled interviews, because they cannot change."""
    if interview.status != InterviewStatus.SCHEDULED:
        raise ConflictError(
            "INTERVIEW_NOT_SCHEDULED", f"This interview is already {interview.status}."
        )


def get_scheduled_interview_for_change(db: Session, interview_id: int) -> Interview:
    """Return a scheduled interview and lock it."""
    interview = get_interview_by_id(db, interview_id, lock=True)
    check_is_scheduled(interview)
    return interview


def update_interview(db: Session, interview_id: int, data: InterviewUpdate) -> Interview:
    """Change only the fields that were sent. The new time must be free."""
    interview = get_scheduled_interview_for_change(db, interview_id)
    application = get_application_by_id(db, interview.application_id)
    check_time_is_free(
        db,
        application.candidate_id,
        data.interviewer_email or interview.interviewer_email,
        data.scheduled_at or interview.scheduled_at,
        data.duration_minutes or interview.duration_minutes,
        ignored_interview_id=interview.id,
    )
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(interview, field, value)
    db.commit()
    return interview


def cancel_interview(db: Session, interview_id: int) -> Interview:
    """Cancel a scheduled interview. The record stays in the database."""
    interview = get_scheduled_interview_for_change(db, interview_id)
    interview.status = InterviewStatus.CANCELLED
    db.commit()
    return interview


def add_feedback(db: Session, user: User, interview_id: int, data: InterviewFeedback) -> Interview:
    """Save the feedback and complete the interview. HR changes the application status later."""
    interview = get_interview_for_user(db, user, interview_id, lock=True)
    check_is_scheduled(interview)
    interview.feedback = data.feedback
    interview.status = InterviewStatus.COMPLETED
    db.commit()
    return interview
