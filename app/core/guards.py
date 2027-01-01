"""Dependencies that protect endpoints."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import DbSession
from app.core.errors import ForbiddenError, UnauthorizedError
from app.models.user import HR_ROLES, User, UserRole
from app.services import auth_service

# auto_error is off so that a missing token gives our own error shape.
bearer_scheme = HTTPBearer(auto_error=False)


def get_logged_in_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("NOT_LOGGED_IN", "Log in to use this API.")
    return auth_service.get_user_from_access_token(db, credentials.credentials)


# Only for the account APIs that must work with a temporary password.
LoggedInUser = Annotated[User, Depends(get_logged_in_user)]


def get_current_user(user: LoggedInUser) -> User:
    if user.must_change_password:
        raise ForbiddenError("PASSWORD_CHANGE_REQUIRED", "Change your temporary password first.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    if credentials is None:
        return None
    return get_current_user(get_logged_in_user(db, credentials))


# For public endpoints that show more to some users.
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    """Build a guard that lets only these roles use an endpoint."""

    def check_role(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("NOT_ALLOWED", "Your role is not allowed to do this.")
        return user

    return check_role


# Use this in a route when the function does not need the user.
HR_ONLY = [Depends(require_roles(*HR_ROLES))]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
