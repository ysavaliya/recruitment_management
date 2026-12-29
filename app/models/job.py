"""The jobs table."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class JobStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


def get_enum_values(enum_class: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_class]


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    department: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    required_skills: Mapped[list[str]] = mapped_column(ARRAY(Text))
    min_experience_years: Mapped[float] = mapped_column(Numeric(3, 1, asdecimal=False))
    location: Mapped[str] = mapped_column(String(100))
    # SQLAlchemy saves enum names (OPEN) by default. values_callable makes it save "open".
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=20, values_callable=get_enum_values)
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
