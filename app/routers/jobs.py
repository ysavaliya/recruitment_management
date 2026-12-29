"""Job opening endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.models.job import Job
from app.schemas.application import (
    ApplicationListItem,
    ApplyRequest,
    ApplyResponse,
    JobApplicationListQuery,
    JobApplicationSummary,
)
from app.schemas.common import PaginatedResponse
from app.schemas.job import JobCreate, JobListQuery, JobResponse, JobUpdate
from app.services import application_service, job_service

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(data: JobCreate, db: DbSession) -> Job:
    return job_service.create_job(db, data)


@router.get("")
def list_jobs(
    query: Annotated[JobListQuery, Query()], db: DbSession
) -> PaginatedResponse[JobResponse]:
    jobs, total = job_service.list_jobs(db, query)
    return PaginatedResponse(items=jobs, total=total, page=query.page, limit=query.limit)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: int, db: DbSession) -> Job:
    return job_service.get_job_by_id(db, job_id)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(job_id: int, data: JobUpdate, db: DbSession) -> Job:
    return job_service.update_job(db, job_id, data)


@router.post("/{job_id}/close", response_model=JobResponse)
def close_job(job_id: int, db: DbSession) -> Job:
    return job_service.close_job(db, job_id)


@router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED)
def apply_for_job(job_id: int, data: ApplyRequest, db: DbSession) -> ApplyResponse:
    application = application_service.apply_for_job(db, job_id, data)
    return ApplyResponse(
        application_id=application.id,
        job_title=application.job.title,
        status=application.status,
        applied_at=application.created_at,
    )


@router.get("/{job_id}/applications")
def list_job_applications(
    job_id: int, query: Annotated[JobApplicationListQuery, Query()], db: DbSession
) -> PaginatedResponse[ApplicationListItem]:
    applications, total = application_service.list_job_applications(db, job_id, query)
    return PaginatedResponse(items=applications, total=total, page=query.page, limit=query.limit)


@router.get("/{job_id}/summary")
def get_job_summary(job_id: int, db: DbSession) -> JobApplicationSummary:
    counts = application_service.count_job_applications(db, job_id)
    return JobApplicationSummary(job_id=job_id, total=sum(counts.values()), by_status=counts)
