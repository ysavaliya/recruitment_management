"""Request and response shapes for user accounts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.user import UserRole, UserStatus
from app.schemas.auth import NewPassword
from app.schemas.common import FilterText, PaginationQuery, reject_null, require_one_field


class UserListQuery(PaginationQuery):
    status: UserStatus | None = None
    role: UserRole | None = None
    search: FilterText | None = Field(default=None, description="Part of the name or email")


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: UserRole | None = None
    # A user cannot go back to pending.
    status: Literal[UserStatus.ACTIVE, UserStatus.DISABLED] | None = None

    _reject_null = field_validator("*", mode="before")(reject_null)
    _require_one_field = model_validator(mode="after")(require_one_field)


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temporary_password: NewPassword


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: UserRole | None
    status: UserStatus
    must_change_password: bool
    created_at: datetime
    updated_at: datetime
