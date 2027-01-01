"""Response shape for user accounts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole, UserStatus


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: UserRole | None
    status: UserStatus
    created_at: datetime
    updated_at: datetime
