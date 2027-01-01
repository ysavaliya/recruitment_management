"""Dependencies that protect endpoints."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import DbSession
from app.core.errors import UnauthorizedError
from app.models.user import User
from app.services import auth_service

# auto_error is off so that a missing token gives our own error shape.
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("NOT_LOGGED_IN", "Log in to use this API.")
    return auth_service.get_user_from_access_token(db, credentials.credentials)


# Routes use this as a type to require login and receive the user.
CurrentUser = Annotated[User, Depends(get_current_user)]
