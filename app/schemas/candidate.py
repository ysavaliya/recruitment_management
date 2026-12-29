"""Request and response shapes for candidates."""

import re
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.common import (
    ExperienceYears,
    FilterText,
    PaginationQuery,
    ShortText,
    SkillList,
    reject_null,
    require_one_field,
)


def remove_phone_separators(phone: str) -> str:
    return re.sub(r"[\s-]", "", phone)


def clean_phone(phone: str) -> str:
    """Remove spaces and dashes, then check the format."""
    phone = remove_phone_separators(phone)
    if not re.fullmatch(r"\+?[0-9]{7,15}", phone):
        raise ValueError("Phone must have 7 to 15 digits, with an optional + at the start.")
    return phone


# EmailStr already trims spaces.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Phone = Annotated[str, AfterValidator(clean_phone)]
Education = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ResumeSummary = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class CandidateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText
    email: Email
    phone: Phone
    education: Education
    experience_years: ExperienceYears
    skills: SkillList
    resume_url: HttpUrl | None = None
    resume_summary: ResumeSummary | None = None


class CandidateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText | None = None
    email: Email | None = None
    phone: Phone | None = None
    education: Education | None = None
    experience_years: ExperienceYears | None = None
    skills: SkillList | None = None
    resume_url: HttpUrl | None = None
    resume_summary: ResumeSummary | None = None

    # The resume fields are not listed, because null clears them.
    _reject_null = field_validator(
        "name", "email", "phone", "education", "experience_years", "skills", mode="before"
    )(reject_null)
    _require_one_field = model_validator(mode="after")(require_one_field)


class CandidateListQuery(PaginationQuery):
    search: FilterText | None = Field(default=None, description="Part of the name, email or phone")
    skill: FilterText | None = None
    min_experience: ExperienceYears | None = None


class CandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    education: str
    experience_years: float
    skills: list[str]
    resume_url: str | None
    resume_summary: str | None
    created_at: datetime
    updated_at: datetime
