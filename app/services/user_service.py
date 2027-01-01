"""Business rules and database queries for user accounts."""

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import SignupRequest
from app.schemas.user import ResetPasswordRequest, UserListQuery, UserUpdate
from app.services.auth_service import end_all_sessions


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


def build_user_not_found_error() -> NotFoundError:
    """Return the 404 error for a missing user."""
    return NotFoundError("USER_NOT_FOUND", "User not found.")


def get_user_by_id(db: Session, user_id: int) -> User:
    """Return the user, or raise a 404 error."""
    user = db.get(User, user_id)
    if user is None:
        raise build_user_not_found_error()
    return user


def build_user_filters(query: UserListQuery) -> list[ColumnElement[bool]]:
    """Turn the query parameters into WHERE conditions. Empty text means no filter."""
    filters = []
    if query.status:
        filters.append(User.status == query.status)
    if query.role:
        filters.append(User.role == query.role)
    if query.search:
        filters.append(
            or_(
                User.name.icontains(query.search, autoescape=True),
                User.email.icontains(query.search, autoescape=True),
            )
        )
    return filters


def list_users(db: Session, query: UserListQuery) -> tuple[list[User], int]:
    """Return one page of users, newest first, and the total number of matches."""
    filters = build_user_filters(query)
    total = db.scalar(select(func.count()).select_from(User).where(*filters))
    users = db.scalars(
        select(User)
        .where(*filters)
        .order_by(User.id.desc())
        .offset((query.page - 1) * query.limit)
        .limit(query.limit)
    )
    return list(users), total


def get_user_for_change(db: Session, admin: User, user_id: int) -> User:
    """Return another user and lock it. Admins cannot change their own account here."""
    if user_id == admin.id:
        raise ConflictError("OWN_ACCOUNT", "You cannot change your own account here.")

    # Lock both users and read them again. Otherwise two admins could disable each other
    # at the same moment, and no admin would be left. The order prevents a deadlock.
    locked_users = db.scalars(
        select(User)
        .where(User.id.in_([admin.id, user_id]))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    if admin.status != UserStatus.ACTIVE or admin.role != UserRole.ADMIN:
        raise ForbiddenError("NOT_ALLOWED", "Your role is not allowed to do this.")

    for user in locked_users:
        if user.id == user_id:
            return user
    raise build_user_not_found_error()


def update_user(db: Session, admin: User, user_id: int, data: UserUpdate) -> User:
    """Approve or disable a user, or change the role. An active user must have a role."""
    user = get_user_for_change(db, admin, user_id)
    new_role = data.role or user.role
    new_status = data.status or user.status
    if new_status == UserStatus.ACTIVE and new_role is None:
        raise ConflictError("ROLE_REQUIRED", "Choose a role to approve this user.")

    user.role = new_role
    user.status = new_status
    if new_status == UserStatus.DISABLED:
        end_all_sessions(db, user)
    db.commit()
    return user


def reset_password(db: Session, admin: User, user_id: int, data: ResetPasswordRequest) -> None:
    """Set a temporary password and end all sessions. The user must change it after login."""
    user = get_user_for_change(db, admin, user_id)
    user.password_hash = hash_password(data.temporary_password.get_secret_value())
    user.must_change_password = True
    end_all_sessions(db, user)
    db.commit()
