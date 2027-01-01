"""Request and response shapes for interviews."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.interview import InterviewStatus
from app.schemas.common import (
    Email,
    PaginationQuery,
    ShortText,
    reject_null,
    require_one_field,
)


def check_future(value: datetime) -> datetime:
    if value <= datetime.now(UTC):
        raise ValueError("The interview time must be in the future.")
    # Python and PostgreSQL cannot handle times after the year 9999.
    if value.year >= 9999:
        raise ValueError("The interview time is too far in the future.")
    return value


# AwareDatetime rejects a time without a timezone.
FutureTime = Annotated[AwareDatetime, AfterValidator(check_future)]
DurationMinutes = Annotated[int, Field(ge=5, le=480)]
Feedback = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class InterviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    round_name: ShortText
    scheduled_at: FutureTime
    duration_minutes: DurationMinutes = 60
    interviewer_name: ShortText
    interviewer_email: Email


class InterviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    round_name: ShortText | None = None
    scheduled_at: FutureTime | None = None
    duration_minutes: DurationMinutes | None = None
    interviewer_name: ShortText | None = None
    interviewer_email: Email | None = None

    _reject_null = field_validator("*", mode="before")(reject_null)
    _require_one_field = model_validator(mode="after")(require_one_field)


class InterviewFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feedback: Feedback


class MyInterviewListQuery(PaginationQuery):
    status: InterviewStatus | None = None


class InterviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    round_name: str
    scheduled_at: datetime
    duration_minutes: int
    interviewer_name: str
    interviewer_email: str
    status: InterviewStatus
    feedback: str | None
    created_at: datetime
    updated_at: datetime
