"""Business rules and database queries for applications."""

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError
from app.models.application import Application, ApplicationHistory, ApplicationStatus
from app.models.candidate import Candidate
from app.models.interview import Interview, InterviewStatus
from app.models.job import Job
from app.models.user import HR_ROLES, User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationListQuery,
    ApplicationStatusUpdate,
    ApplyRequest,
    JobApplicationListQuery,
)
from app.services.candidate_service import get_candidate_by_email, get_candidate_by_id
from app.services.job_service import get_job_by_id, get_open_job_for_change

# Where an application can go from each status. Rejected and selected are final.
ALLOWED_STATUS_CHANGES = {
    ApplicationStatus.APPLIED: {ApplicationStatus.UNDER_REVIEW, ApplicationStatus.REJECTED},
    ApplicationStatus.UNDER_REVIEW: {ApplicationStatus.SHORTLISTED, ApplicationStatus.REJECTED},
    ApplicationStatus.SHORTLISTED: {ApplicationStatus.SELECTED, ApplicationStatus.REJECTED},
    ApplicationStatus.REJECTED: set(),
    ApplicationStatus.SELECTED: set(),
}
FINAL_STATUSES = {ApplicationStatus.REJECTED, ApplicationStatus.SELECTED}


def build_duplicate_error() -> ConflictError:
    """Return the 409 error for a second application to the same job."""
    return ConflictError(
        "DUPLICATE_APPLICATION", "This candidate has already applied for this job."
    )


def has_applied(db: Session, job: Job, candidate: Candidate) -> bool:
    """Check if the candidate already has an application for this job."""
    application_id = db.scalar(
        select(Application.id).where(
            Application.job_id == job.id, Application.candidate_id == candidate.id
        )
    )
    return application_id is not None


def save_application(
    db: Session, job: Job, candidate: Candidate, resume_url: str | None
) -> Application:
    """Save the application with its first history row. One candidate can apply to a job once."""
    if has_applied(db, job, candidate):
        raise build_duplicate_error()

    application = Application(
        job=job,
        candidate=candidate,
        status=ApplicationStatus.APPLIED,
        resume_url=resume_url,
        history=[ApplicationHistory(to_status=ApplicationStatus.APPLIED)],
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise build_duplicate_error() from error
    return application


def get_or_add_candidate(db: Session, data: ApplyRequest) -> Candidate:
    """Find the candidate by email, or add a new one without committing."""
    candidate = get_candidate_by_email(db, data.email)
    if candidate is not None:
        # This API is public, so it must not change a profile that already exists.
        return candidate

    candidate = Candidate(**data.model_dump(mode="json"))
    try:
        # A savepoint undoes only this insert if it fails, not the whole transaction.
        with db.begin_nested():
            db.add(candidate)
    except IntegrityError:
        # Another request saved the same email after we looked for it.
        return get_candidate_by_email(db, data.email)
    return candidate


def apply_for_job(db: Session, job_id: int, data: ApplyRequest) -> Application:
    """Handle a public application. A new candidate and the application are saved together."""
    job = get_open_job_for_change(db, job_id)
    candidate = get_or_add_candidate(db, data)
    return save_application(db, job, candidate, str(data.resume_url))


def create_application(db: Session, data: ApplicationCreate) -> Application:
    """Let HR add an application for an existing candidate and an open job."""
    job = get_open_job_for_change(db, data.job_id)
    candidate = get_candidate_by_id(db, data.candidate_id)
    resume_url = str(data.resume_url) if data.resume_url else None
    return save_application(db, job, candidate, resume_url)


def build_application_not_found_error() -> NotFoundError:
    """Return the 404 error for a missing application."""
    return NotFoundError("APPLICATION_NOT_FOUND", "Application not found.")


def get_application_by_id(db: Session, application_id: int, lock: bool = False) -> Application:
    """Return the application, or raise a 404 error. Use lock=True before changing it."""
    application = db.get(Application, application_id, with_for_update=lock)
    if application is None:
        raise build_application_not_found_error()
    return application


def get_application_for_user(db: Session, user: User, application_id: int) -> Application:
    """Return the application. An interviewer needs an interview in it that is not cancelled."""
    application = get_application_by_id(db, application_id)
    if user.role in HR_ROLES:
        return application

    own_interview_id = db.scalar(
        select(Interview.id)
        .where(
            Interview.application_id == application_id,
            Interview.interviewer_email == user.email,
            Interview.status != InterviewStatus.CANCELLED,
        )
        .limit(1)
    )
    # 404 instead of 403, so an interviewer cannot find out which applications exist.
    if own_interview_id is None:
        raise build_application_not_found_error()
    return application


def build_application_filters(query: ApplicationListQuery) -> list[ColumnElement[bool]]:
    """Turn the query parameters into WHERE conditions."""
    filters = []
    if query.status:
        filters.append(Application.status == query.status)
    if query.job_id is not None:
        filters.append(Application.job_id == query.job_id)
    if query.candidate_id is not None:
        filters.append(Application.candidate_id == query.candidate_id)
    return filters


def list_applications(db: Session, query: ApplicationListQuery) -> tuple[list[Application], int]:
    """Return one page of applications, newest first, and the total number of matches."""
    filters = build_application_filters(query)
    total = db.scalar(select(func.count()).select_from(Application).where(*filters))
    applications = db.scalars(
        select(Application)
        .where(*filters)
        # Loads jobs and candidates in the same query, not with extra queries for every row.
        .options(joinedload(Application.job), joinedload(Application.candidate))
        .order_by(Application.id.desc())
        .offset((query.page - 1) * query.limit)
        .limit(query.limit)
    )
    return list(applications), total


def list_job_applications(
    db: Session, job_id: int, query: JobApplicationListQuery
) -> tuple[list[Application], int]:
    """Return one page of a job's applications, newest first, and the total number of matches."""
    get_job_by_id(db, job_id)
    return list_applications(db, ApplicationListQuery(job_id=job_id, **query.model_dump()))


def list_candidate_applications(db: Session, candidate_id: int) -> list[Application]:
    """Return all applications of a candidate, newest first."""
    get_candidate_by_id(db, candidate_id)
    applications = db.scalars(
        select(Application)
        .where(Application.candidate_id == candidate_id)
        .options(joinedload(Application.job), joinedload(Application.candidate))
        .order_by(Application.id.desc())
    )
    return list(applications)


def count_job_applications(db: Session, job_id: int) -> dict[ApplicationStatus, int]:
    """Count a job's applications in each status, including statuses with none."""
    get_job_by_id(db, job_id)
    rows = db.execute(
        select(Application.status, func.count())
        .where(Application.job_id == job_id)
        .group_by(Application.status)
    )
    # The query returns only statuses that have applications, so start from zero for all.
    counts = dict.fromkeys(ApplicationStatus, 0)
    for status, count in rows:
        counts[status] = count
    return counts


def cancel_scheduled_interviews(db: Session, application_id: int) -> None:
    """Cancel the interviews that are no longer needed, without committing."""
    db.execute(
        update(Interview)
        .where(
            Interview.application_id == application_id,
            Interview.status == InterviewStatus.SCHEDULED,
        )
        .values(status=InterviewStatus.CANCELLED)
    )


def change_application_status(
    db: Session, application_id: int, data: ApplicationStatusUpdate
) -> Application:
    """Move the application to an allowed status and save the change in its history."""
    # The lock makes a second change wait, so it is checked against the newest status.
    application = get_application_by_id(db, application_id, lock=True)
    old_status = application.status
    if data.status not in ALLOWED_STATUS_CHANGES[old_status]:
        raise ConflictError(
            "INVALID_STATUS_CHANGE",
            f"An application cannot move from {old_status} to {data.status}.",
        )

    application.status = data.status
    db.add(
        ApplicationHistory(
            application_id=application.id,
            from_status=old_status,
            to_status=data.status,
            note=data.note,
        )
    )
    if data.status in FINAL_STATUSES:
        cancel_scheduled_interviews(db, application.id)
    db.commit()
    return application


def get_application_history(db: Session, application_id: int) -> list[ApplicationHistory]:
    """Return every status change of the application, oldest first."""
    return get_application_by_id(db, application_id).history
