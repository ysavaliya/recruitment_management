"""Business rules for login, tokens and changing a password."""

from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import UnauthorizedError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    read_access_token,
    verify_password,
)
from app.models.user import RefreshToken, User, UserStatus
from app.schemas.auth import ChangePasswordRequest, LoginRequest, TokenResponse
from app.services import login_attempt_service


def build_invalid_token_error() -> UnauthorizedError:
    """Return the same error for every token problem, so it gives no hints."""
    return UnauthorizedError("INVALID_TOKEN", "Your login is not valid anymore. Log in again.")


def add_tokens(db: Session, user: User) -> TokenResponse:
    """Create an access token and a refresh token, without committing."""
    refresh_token = create_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )
    )
    return TokenResponse(
        access_token=create_access_token(user.id, user.token_version),
        refresh_token=refresh_token,
        expires_in=settings.access_token_minutes * 60,
    )


def log_in(db: Session, data: LoginRequest) -> TokenResponse:
    """Check the email and password, and return new tokens. Too many failures block the email."""
    attempt = login_attempt_service.start_attempt(db, data.email)
    # The lock stops a login with the old password while that password is being changed.
    user = db.scalar(select(User).where(User.email == data.email).with_for_update())
    password_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    is_password_correct = verify_password(data.password.get_secret_value(), password_hash)

    # One message for every case, so nobody can find out which emails have an account.
    if user is None or not is_password_correct or user.status != UserStatus.ACTIVE:
        login_attempt_service.count_failure(attempt)
        db.commit()
        raise UnauthorizedError(
            "LOGIN_FAILED",
            "The email or password is wrong, or the account is not approved.",
        )

    login_attempt_service.clear_attempts(db, attempt)
    db.execute(
        delete(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.expires_at <= datetime.now(UTC)
        )
    )
    tokens = add_tokens(db, user)
    db.commit()
    return tokens


def end_all_sessions(db: Session, user: User) -> None:
    """Stop every access and refresh token of the user, without committing."""
    user.token_version += 1
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))


def refresh_tokens(db: Session, refresh_token: str) -> TokenResponse:
    """Swap a refresh token for new tokens. Each refresh token works only once."""
    has_this_token = RefreshToken.token_hash == hash_refresh_token(refresh_token)
    user_id = db.scalar(select(RefreshToken.user_id).where(has_this_token))
    if user_id is None:
        raise build_invalid_token_error()

    # Lock the user before reading the token, so two requests cannot both use it.
    user = db.get(User, user_id, with_for_update=True)
    token = db.scalar(select(RefreshToken).where(has_this_token))
    if token is None or token.expires_at <= datetime.now(UTC):
        raise build_invalid_token_error()
    if user.status != UserStatus.ACTIVE:
        raise build_invalid_token_error()

    if token.used_at is not None:
        # Someone has a copy of this token. We cannot tell who is the real user.
        end_all_sessions(db, user)
        db.commit()
        raise build_invalid_token_error()

    token.used_at = datetime.now(UTC)
    tokens = add_tokens(db, user)
    db.commit()
    return tokens


def log_out(db: Session, refresh_token: str) -> None:
    """Delete the refresh token. An unknown token is not an error."""
    db.execute(
        delete(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(refresh_token),
            # Used tokens must stay, because they show us when a copy is used.
            RefreshToken.used_at.is_(None),
        )
    )
    db.commit()


def get_user_from_access_token(db: Session, access_token: str) -> User:
    """Return the active user this access token belongs to, or raise a 401 error."""
    try:
        payload = read_access_token(access_token)
    except jwt.InvalidTokenError as error:
        raise build_invalid_token_error() from error

    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != UserStatus.ACTIVE or user.token_version != payload["version"]:
        raise build_invalid_token_error()
    return user


def change_password(db: Session, user: User, data: ChangePasswordRequest) -> None:
    """Save a new password and end all sessions, so the user must log in again."""
    # Counted like a login, or someone with a stolen token could keep guessing here.
    attempt = login_attempt_service.start_attempt(db, user.email)
    db.refresh(user, with_for_update=True)
    if not verify_password(data.current_password.get_secret_value(), user.password_hash):
        login_attempt_service.count_failure(attempt)
        db.commit()
        raise UnauthorizedError("WRONG_PASSWORD", "The current password is wrong.")

    user.password_hash = hash_password(data.new_password.get_secret_value())
    user.must_change_password = False
    login_attempt_service.clear_attempts(db, attempt)
    end_all_sessions(db, user)
    db.commit()
