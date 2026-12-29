"""Job opening endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.models.job import Job
from app.schemas.common import PaginatedResponse
from app.schemas.job import JobCreate, JobListQuery, JobResponse, JobUpdate
from app.services import job_service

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
