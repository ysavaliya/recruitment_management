"""Shapes and checks shared by many APIs."""

from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
FilterText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
# EmailStr already trims spaces.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
# One decimal place is allowed, such as 2.5.
ExperienceYears = Annotated[float, Field(ge=0, le=60, multiple_of=0.1, allow_inf_nan=False)]


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorResponse(BaseModel):
    error: ErrorBody


class MessageResponse(BaseModel):
    message: str


class PaginationQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


class PaginatedResponse[Item](BaseModel):
    items: list[Item]
    total: int
    page: int
    limit: int


def reject_null(value: Any) -> Any:
    """Stop an update from setting a required column to null."""
    # In update schemas None only means "not sent". Pydantic does not validate defaults,
    # so this runs only when the client really sends null.
    if value is None:
        raise ValueError("This field cannot be null.")
    return value


def require_one_field[Schema: BaseModel](data: Schema) -> Schema:
    """Stop an update with an empty body."""
    if not data.model_fields_set:
        raise ValueError("Send at least one field to update.")
    return data


def clean_skills(skills: list[str]) -> list[str]:
    """Remove empty values and duplicates. "Python" and "python" count as the same skill."""
    unique_skills: dict[str, str] = {}
    for skill in skills:
        if skill:
            unique_skills.setdefault(skill.lower(), skill)
    return list(unique_skills.values())


SkillName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]
SkillList = Annotated[list[SkillName], Field(max_length=50), AfterValidator(clean_skills)]
