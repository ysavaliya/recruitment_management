"""Dependencies that protect endpoints."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import DbSession
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import (
    RateLimiter,
    apply_limiter,
    login_limiter,
    public_jobs_limiter,
    refresh_limiter,
    signup_limiter,
    user_limiter,
)
from app.models.user import HR_ROLES, User, UserRole
from app.services import auth_service

# auto_error is off so that a missing token gives our own error shape.
bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_by_ip(limiter: RateLimiter) -> Callable[[Request], None]:
    """Build a guard that limits the requests from one IP address."""

    def check_limit(request: Request) -> None:
        limiter.check(get_client_ip(request))

    return check_limit


LOGIN_LIMIT = [Depends(limit_by_ip(login_limiter))]
SIGNUP_LIMIT = [Depends(limit_by_ip(signup_limiter))]
REFRESH_LIMIT = [Depends(limit_by_ip(refresh_limiter))]
APPLY_LIMIT = [Depends(limit_by_ip(apply_limiter))]


def get_logged_in_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("NOT_LOGGED_IN", "Log in to use this API.")
    user = auth_service.get_user_from_access_token(db, credentials.credentials)
    user_limiter.check(str(user.id))
    return user


# Only for the account APIs that must work with a temporary password.
LoggedInUser = Annotated[User, Depends(get_logged_in_user)]


def get_current_user(user: LoggedInUser) -> User:
    if user.must_change_password:
        raise ForbiddenError("PASSWORD_CHANGE_REQUIRED", "Change your temporary password first.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    if credentials is None:
        public_jobs_limiter.check(get_client_ip(request))
        return None
    return get_current_user(get_logged_in_user(db, credentials))


# For the public job endpoints, which show more to some users.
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
