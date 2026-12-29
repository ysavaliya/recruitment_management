"""Request and response shapes for jobs."""

from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.job import JobStatus
from app.schemas.common import (
    ExperienceYears,
    FilterText,
    PaginationQuery,
    ShortText,
    SkillList,
    reject_null,
    require_one_field,
)

JobTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
JobDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: JobTitle
    department: ShortText
    description: JobDescription
    required_skills: SkillList
    min_experience_years: ExperienceYears
    location: ShortText


class JobUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: JobTitle | None = None
    department: ShortText | None = None
    description: JobDescription | None = None
    required_skills: SkillList | None = None
    min_experience_years: ExperienceYears | None = None
    location: ShortText | None = None

    _reject_null = field_validator("*", mode="before")(reject_null)
    _require_one_field = model_validator(mode="after")(require_one_field)


class JobListQuery(PaginationQuery):
    status: JobStatus | None = None
    department: FilterText | None = None
    location: FilterText | None = None
    search: FilterText | None = Field(default=None, description="Part of the job title")


class JobResponse(BaseModel):
    # Lets Pydantic read values from a Job database object.
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    department: str
    description: str
    required_skills: list[str]
    min_experience_years: float
    location: str
    status: JobStatus
    created_at: datetime
    updated_at: datetime
