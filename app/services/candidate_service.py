"""Business rules and database queries for candidates."""

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models.candidate import Candidate
from app.schemas.candidate import (
    CandidateCreate,
    CandidateListQuery,
    CandidateUpdate,
    remove_phone_separators,
)


def commit_candidate(db: Session) -> None:
    """Save the changes, or raise a 409 error if the email is already used."""
    # Email is the only unique column. Letting the database check it is safe
    # even when two requests with the same email arrive together.
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(
            "DUPLICATE_EMAIL", "A candidate with this email already exists."
        ) from error


def create_candidate(db: Session, data: CandidateCreate) -> Candidate:
    """Save a new candidate. The email must be unique."""
    # JSON mode turns the resume link from a URL object into text.
    candidate = Candidate(**data.model_dump(mode="json"))
    db.add(candidate)
    commit_candidate(db)
    return candidate


def get_candidate_by_id(db: Session, candidate_id: int) -> Candidate:
    """Return the candidate, or raise a 404 error."""
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise NotFoundError("CANDIDATE_NOT_FOUND", "Candidate not found.")
    return candidate


def get_candidate_by_email(db: Session, email: str) -> Candidate | None:
    """Return the candidate with this lowercase email, or None."""
    return db.scalar(select(Candidate).where(Candidate.email == email))


def build_search_filter(search: str) -> ColumnElement[bool]:
    """Match part of the name, email or phone."""
    matches = [
        Candidate.name.icontains(search, autoescape=True),
        Candidate.email.icontains(search, autoescape=True),
    ]
    # Phones are saved without spaces and dashes, so remove them here too.
    phone_search = remove_phone_separators(search)
    if phone_search:
        matches.append(Candidate.phone.contains(phone_search, autoescape=True))
    return or_(*matches)


def build_skill_filter(skill: str) -> ColumnElement[bool]:
    """Match candidates who have this skill, ignoring upper and lower case."""
    # unnest turns the list into rows, so each skill can be compared in lowercase.
    skill_name = func.unnest(Candidate.skills).column_valued("skill_name")
    return select(skill_name).where(func.lower(skill_name) == skill.lower()).exists()


def build_candidate_filters(query: CandidateListQuery) -> list[ColumnElement[bool]]:
    """Turn the query parameters into WHERE conditions. Empty text means no filter."""
    filters = []
    if query.search:
        filters.append(build_search_filter(query.search))
    if query.skill:
        filters.append(build_skill_filter(query.skill))
    if query.min_experience is not None:
        filters.append(Candidate.experience_years >= query.min_experience)
    return filters


def list_candidates(db: Session, query: CandidateListQuery) -> tuple[list[Candidate], int]:
    """Return one page of candidates, newest first, and the total number of matches."""
    filters = build_candidate_filters(query)
    total = db.scalar(select(func.count()).select_from(Candidate).where(*filters))
    candidates = db.scalars(
        select(Candidate)
        .where(*filters)
        .order_by(Candidate.id.desc())
        .offset((query.page - 1) * query.limit)
        .limit(query.limit)
    )
    return list(candidates), total


def update_candidate(db: Session, candidate_id: int, data: CandidateUpdate) -> Candidate:
    """Change only the fields that were sent. The email must stay unique."""
    candidate = get_candidate_by_id(db, candidate_id)
    for field, value in data.model_dump(mode="json", exclude_unset=True).items():
        setattr(candidate, field, value)
    commit_candidate(db)
    return candidate
