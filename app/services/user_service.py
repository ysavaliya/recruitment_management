"""Business rules and database queries for user accounts."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import SignupRequest


def add_user(
    db: Session, data: SignupRequest, status: UserStatus, role: UserRole | None = None
) -> User:
    """Save a new user, or raise a 409 error if the email is already used."""
    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password.get_secret_value()),
        status=status,
        role=role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("DUPLICATE_EMAIL", "A user with this email already exists.") from error
    return user


def sign_up(db: Session, data: SignupRequest) -> None:
    """Save a pending user. An admin must approve it before the user can log in."""
    try:
        add_user(db, data, UserStatus.PENDING)
    except ConflictError:
        # Signup is public. An error here would tell a stranger who has an account.
        return


def create_admin(db: Session, data: SignupRequest) -> User:
    """Save an active admin. Only the create_admin script uses this, never an API."""
    return add_user(db, data, UserStatus.ACTIVE, UserRole.ADMIN)
