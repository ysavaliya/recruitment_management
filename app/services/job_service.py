"""Business rules and database queries for jobs."""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models.job import Job, JobStatus
from app.schemas.job import JobCreate, JobListQuery, JobUpdate


def create_job(db: Session, data: JobCreate) -> Job:
    """Save a new job. It always starts as open."""
    job = Job(**data.model_dump(), status=JobStatus.OPEN)
    db.add(job)
    db.commit()
    return job


def build_job_not_found_error() -> NotFoundError:
    """Return the 404 error for a missing job."""
    return NotFoundError("JOB_NOT_FOUND", "Job not found.")


def get_job_by_id(db: Session, job_id: int) -> Job:
    """Return the job, or raise a 404 error."""
    job = db.get(Job, job_id)
    if job is None:
        raise build_job_not_found_error()
    return job


def get_visible_job(db: Session, job_id: int, can_see_closed: bool) -> Job:
    """Return the job. People who cannot see closed jobs get a 404 error for them."""
    job = get_job_by_id(db, job_id)
    if job.status == JobStatus.CLOSED and not can_see_closed:
        raise build_job_not_found_error()
    return job


def get_open_job_for_change(db: Session, job_id: int) -> Job:
    """Return an open job and lock its row, or raise an error if it is missing or closed."""
    # The lock makes a second request wait, so nobody can edit a job while it is being closed.
    job = db.get(Job, job_id, with_for_update=True)
    if job is None:
        raise build_job_not_found_error()
    if job.status == JobStatus.CLOSED:
        raise ConflictError("JOB_CLOSED", "This job is closed.")
    return job


def build_job_filters(query: JobListQuery) -> list[ColumnElement[bool]]:
    """Turn the query parameters into WHERE conditions. Empty text means no filter."""
    filters = []
    if query.status:
        filters.append(Job.status == query.status)
    if query.department:
        filters.append(func.lower(Job.department) == query.department.lower())
    if query.location:
        filters.append(func.lower(Job.location) == query.location.lower())
    if query.search:
        # autoescape treats % and _ as normal characters, not as wildcards.
        filters.append(Job.title.icontains(query.search, autoescape=True))
    return filters


def list_jobs(db: Session, query: JobListQuery, can_see_closed: bool) -> tuple[list[Job], int]:
    """Return one page of jobs, newest first, and the total number of matches."""
    filters = build_job_filters(query)
    if not can_see_closed:
        filters.append(Job.status == JobStatus.OPEN)
    total = db.scalar(select(func.count()).select_from(Job).where(*filters))
    jobs = db.scalars(
        select(Job)
        .where(*filters)
        .order_by(Job.id.desc())
        .offset((query.page - 1) * query.limit)
        .limit(query.limit)
    )
    return list(jobs), total


def update_job(db: Session, job_id: int, data: JobUpdate) -> Job:
    """Change only the fields that were sent. A closed job cannot be edited."""
    job = get_open_job_for_change(db, job_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    db.commit()
    return job


def close_job(db: Session, job_id: int) -> Job:
    """Close an open job. The record stays in the database."""
    job = get_open_job_for_change(db, job_id)
    job.status = JobStatus.CLOSED
    db.commit()
    return job
