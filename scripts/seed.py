"""Adds sample data. Run it from the project folder: python -m scripts.seed"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.application import Application, ApplicationStatus
from app.models.candidate import Candidate
from app.models.job import Job, JobStatus
from app.models.user import User, UserRole
from app.schemas.application import ApplicationCreate, ApplicationStatusUpdate
from app.schemas.candidate import CandidateCreate
from app.schemas.interview import InterviewCreate, InterviewFeedback
from app.schemas.job import JobCreate
from app.services import (
    application_service,
    candidate_service,
    interview_service,
    job_service,
)

JOBS = [
    JobCreate(
        title="Backend Developer (sample)",
        department="Engineering",
        description="Build and maintain our APIs.",
        required_skills=["Python", "FastAPI", "PostgreSQL"],
        min_experience_years=2,
        location="Ahmedabad",
    ),
    JobCreate(
        title="Frontend Developer (sample)",
        department="Engineering",
        description="Build our web app.",
        required_skills=["React", "TypeScript"],
        min_experience_years=1.5,
        location="Remote",
    ),
    JobCreate(
        title="HR Executive (sample)",
        department="Human Resources",
        description="Manage hiring and onboarding.",
        required_skills=["Recruitment", "Communication"],
        min_experience_years=1,
        location="Pune",
    ),
]

CANDIDATES = [
    CandidateCreate(
        name="Priya Sharma",
        email="priya.sample@example.com",
        phone="+919800000001",
        education="B.Tech in Computer Science",
        experience_years=3.5,
        skills=["Python", "FastAPI", "PostgreSQL"],
        resume_url="https://example.com/resumes/priya.pdf",
        resume_summary="Backend developer who has built payment APIs.",
    ),
    CandidateCreate(
        name="Rahul Mehta",
        email="rahul.sample@example.com",
        phone="+919800000002",
        education="BCA",
        experience_years=2,
        skills=["React", "TypeScript", "Node.js"],
        resume_url="https://example.com/resumes/rahul.pdf",
    ),
    CandidateCreate(
        name="Neha Desai",
        email="neha.sample@example.com",
        phone="+919800000003",
        education="MBA in Human Resources",
        experience_years=4,
        skills=["Recruitment", "Communication"],
    ),
]

UNDER_REVIEW = ApplicationStatus.UNDER_REVIEW
SHORTLISTED = ApplicationStatus.SHORTLISTED
SELECTED = ApplicationStatus.SELECTED
REJECTED = ApplicationStatus.REJECTED


def get_or_create_job(db: Session, data: JobCreate) -> Job:
    job = db.scalar(select(Job).where(Job.title == data.title))
    return job or job_service.create_job(db, data)


def get_or_create_candidate(db: Session, data: CandidateCreate) -> Candidate:
    candidate = candidate_service.get_candidate_by_email(db, data.email)
    return candidate or candidate_service.create_candidate(db, data)


def add_application(
    db: Session, job: Job, candidate: Candidate, statuses: list[ApplicationStatus]
) -> Application | None:
    """Add an application and move it through the statuses. Return None if it already exists."""
    if application_service.has_applied(db, job, candidate):
        return None

    application = application_service.create_application(
        db,
        ApplicationCreate(
            job_id=job.id, candidate_id=candidate.id, resume_url=candidate.resume_url
        ),
    )
    for status in statuses:
        application_service.change_application_status(
            db, application.id, ApplicationStatusUpdate(status=status)
        )
    return application


def add_interviews(db: Session, application: Application) -> None:
    """Add one completed and one scheduled interview."""
    tomorrow = datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
    technical_round = interview_service.schedule_interview(
        db,
        application.id,
        InterviewCreate(
            round_name="Technical round",
            scheduled_at=tomorrow,
            interviewer_name="Amit Verma",
            interviewer_email="amit.sample@example.com",
        ),
    )
    # This user is not saved. Feedback only needs to know who is giving it.
    interviewer = User(email="amit.sample@example.com", role=UserRole.INTERVIEWER)
    interview_service.add_feedback(
        db,
        interviewer,
        technical_round.id,
        InterviewFeedback(feedback="Strong in Python and SQL."),
    )
    interview_service.schedule_interview(
        db,
        application.id,
        InterviewCreate(
            round_name="HR round",
            scheduled_at=tomorrow + timedelta(days=2),
            duration_minutes=30,
            interviewer_name="Kavita Rao",
            interviewer_email="kavita.sample@example.com",
        ),
    )


def seed(db: Session) -> None:
    """Add only the sample records that are missing, so it is safe to run again."""
    backend, frontend, hr = [get_or_create_job(db, data) for data in JOBS]
    priya, rahul, neha = [get_or_create_candidate(db, data) for data in CANDIDATES]

    shortlisted_application = add_application(db, backend, priya, [UNDER_REVIEW, SHORTLISTED])
    if shortlisted_application is not None:
        add_interviews(db, shortlisted_application)
    add_application(db, backend, rahul, [REJECTED])
    add_application(db, frontend, rahul, [UNDER_REVIEW])
    add_application(db, frontend, priya, [])
    add_application(db, hr, neha, [UNDER_REVIEW, SHORTLISTED, SELECTED])

    if hr.status == JobStatus.OPEN:
        job_service.close_job(db, hr.id)


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
    print("Sample data is ready.")
