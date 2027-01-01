"""Signup, login and account endpoints."""

from fastapi import APIRouter, status

from app.core.database import DbSession
from app.core.guards import LOGIN_LIMIT, REFRESH_LIMIT, SIGNUP_LIMIT, LoggedInUser
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    SignupRequest,
    TokenResponse,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserResponse
from app.services import auth_service, user_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/signup", status_code=status.HTTP_202_ACCEPTED, dependencies=SIGNUP_LIMIT)
def sign_up(data: SignupRequest, db: DbSession) -> MessageResponse:
    user_service.sign_up(db, data)
    return MessageResponse(message="Request received. An admin must approve it before you log in.")


@router.post("/login", dependencies=LOGIN_LIMIT)
def log_in(data: LoginRequest, db: DbSession) -> TokenResponse:
    return auth_service.log_in(db, data)


@router.post("/refresh", dependencies=REFRESH_LIMIT)
def refresh_tokens(data: RefreshTokenRequest, db: DbSession) -> TokenResponse:
    return auth_service.refresh_tokens(db, data.refresh_token.get_secret_value())


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def log_out(data: RefreshTokenRequest, db: DbSession) -> None:
    auth_service.log_out(db, data.refresh_token.get_secret_value())


@router.get("/me", response_model=UserResponse)
def get_my_account(user: LoggedInUser) -> User:
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: ChangePasswordRequest, user: LoggedInUser, db: DbSession) -> None:
    auth_service.change_password(db, user, data)
