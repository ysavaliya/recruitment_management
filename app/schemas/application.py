"""Request and response shapes for applications."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, HttpUrl

from app.models.application import ApplicationStatus
from app.schemas.candidate import CandidateCreate, CandidateResponse
from app.schemas.common import PaginationQuery
from app.schemas.job import JobResponse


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


class ApplicationListQuery(PaginationQuery):
    status: ApplicationStatus | None = None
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
