"""Password hashing and login tokens."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

JWT_ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()
# Checked when the email is unknown, so that login takes the same time as for a real user.
DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe())


def hash_password(password: str) -> str:
    """Return a hash that is safe to store. The password cannot be read back from it."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_access_token(user_id: int, token_version: int) -> str:
    """Return a signed token that says who the user is, for a short time."""
    payload = {
        "sub": str(user_id),
        "version": token_version,
        "exp": datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), JWT_ALGORITHM)


def read_access_token(token: str) -> dict[str, Any]:
    """Return the token content. Raises jwt.InvalidTokenError if it is changed or expired."""
    return jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "version", "exp"]},
    )


def create_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """Return the value we store. A fast hash is enough, because the token is long and random."""
    return hashlib.sha256(token.encode()).hexdigest()
