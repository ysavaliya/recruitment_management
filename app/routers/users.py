"""User management endpoints. Only admins can use them."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.database import DbSession
from app.core.guards import AdminUser
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import ResetPasswordRequest, UserListQuery, UserResponse, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("")
def list_users(
    query: Annotated[UserListQuery, Query()], admin: AdminUser, db: DbSession
) -> PaginatedResponse[UserResponse]:
    users, total = user_service.list_users(db, query)
    return PaginatedResponse(items=users, total=total, page=query.page, limit=query.limit)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, admin: AdminUser, db: DbSession) -> User:
    return user_service.get_user_by_id(db, user_id)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(user_id: int, data: UserUpdate, admin: AdminUser, db: DbSession) -> User:
    return user_service.update_user(db, admin, user_id, data)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: int, data: ResetPasswordRequest, admin: AdminUser, db: DbSession
) -> None:
    user_service.reset_password(db, admin, user_id, data)
