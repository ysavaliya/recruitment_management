"""Request and response shapes for applications."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, HttpUrl, StringConstraints

from app.models.application import ApplicationStatus
from app.schemas.candidate import CandidateCreate, CandidateResponse
from app.schemas.common import PaginationQuery
from app.schemas.job import JobResponse

StatusNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ApplyRequest(CandidateCreate):
    """What a candidate sends: the same details as a new candidate, but the resume is required."""

    resume_url: HttpUrl


class ApplyResponse(BaseModel):
    """The apply API is public, so this must never include the saved profile."""

    application_id: int
    job_title: str
    status: ApplicationStatus
    applied_at: datetime


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: int
    candidate_id: int
    resume_url: HttpUrl | None = None


class ApplicationStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus
    note: StatusNote | None = None


class JobApplicationListQuery(PaginationQuery):
    status: ApplicationStatus | None = None


class ApplicationListQuery(JobApplicationListQuery):
    job_id: int | None = None
    candidate_id: int | None = None


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class CandidateSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str


class ApplicationListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ApplicationStatus
    resume_url: str | None
    job: JobSummary
    candidate: CandidateSummary
    created_at: datetime
    updated_at: datetime


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ApplicationStatus
    resume_url: str | None
    job: JobResponse
    candidate: CandidateResponse
    created_at: datetime
    updated_at: datetime


class ApplicationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    note: str | None
    created_at: datetime


class JobApplicationSummary(BaseModel):
    job_id: int
    total: int
    by_status: dict[ApplicationStatus, int]
