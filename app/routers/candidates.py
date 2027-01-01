"""Candidate endpoints. Only HR and admins can use them."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.core.guards import HR_ONLY
from app.models.application import Application
from app.models.candidate import Candidate
from app.schemas.application import ApplicationListItem
from app.schemas.candidate import (
    CandidateCreate,
    CandidateListQuery,
    CandidateResponse,
    CandidateUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services import application_service, candidate_service

router = APIRouter(prefix="/candidates", tags=["Candidates"], dependencies=HR_ONLY)


@router.post("", response_model=CandidateResponse, status_code=status.HTTP_201_CREATED)
def create_candidate(data: CandidateCreate, db: DbSession) -> Candidate:
    return candidate_service.create_candidate(db, data)


@router.get("")
def list_candidates(
    query: Annotated[CandidateListQuery, Query()], db: DbSession
) -> PaginatedResponse[CandidateResponse]:
    candidates, total = candidate_service.list_candidates(db, query)
    return PaginatedResponse(items=candidates, total=total, page=query.page, limit=query.limit)


@router.get("/{candidate_id}", response_model=CandidateResponse)
def get_candidate(candidate_id: int, db: DbSession) -> Candidate:
    return candidate_service.get_candidate_by_id(db, candidate_id)


@router.patch("/{candidate_id}", response_model=CandidateResponse)
def update_candidate(candidate_id: int, data: CandidateUpdate, db: DbSession) -> Candidate:
    return candidate_service.update_candidate(db, candidate_id, data)


@router.get("/{candidate_id}/applications", response_model=list[ApplicationListItem])
def list_candidate_applications(candidate_id: int, db: DbSession) -> list[Application]:
    return application_service.list_candidate_applications(db, candidate_id)
