"""Business rules for blocking login after wrong passwords."""

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import TooManyRequestsError
from app.models.user import LoginAttempt


def get_block_time() -> timedelta:
    """Return how long a block lasts. Old failures stop counting after the same time."""
    return timedelta(minutes=settings.login_block_minutes)


def start_attempt(db: Session, email: str) -> LoginAttempt:
    """Return the locked row for this email, or raise a 429 error if login is blocked."""
    now = datetime.now(UTC)
    # Unknown emails get a row too, so a block does not show who has an account.
    # The update changes nothing. It locks the row, so guesses sent together are counted one by one.
    attempt = db.scalars(
        insert(LoginAttempt)
        .values(email=email, failed_count=0, last_failed_at=now)
        .on_conflict_do_update(index_elements=[LoginAttempt.email], set_={"email": email})
        .returning(LoginAttempt)
    ).one()

    if attempt.locked_until and attempt.locked_until > now:
        raise TooManyRequestsError(
            "LOGIN_BLOCKED",
            "Too many wrong passwords for this email. Try again later.",
            retry_after=math.ceil((attempt.locked_until - now).total_seconds()),
        )
    return attempt


def count_failure(attempt: LoginAttempt) -> None:
    """Count a wrong password, and block the email when it reaches the limit."""
    now = datetime.now(UTC)
    if attempt.last_failed_at <= now - get_block_time():
        attempt.failed_count = 0

    attempt.failed_count += 1
    attempt.last_failed_at = now
    attempt.locked_until = None
    if attempt.failed_count >= settings.max_failed_logins:
        attempt.locked_until = now + get_block_time()


def clear_attempts(db: Session, attempt: LoginAttempt) -> None:
    """Forget the failures of this email after a correct password, and old rows of other emails."""
    db.delete(attempt)
    old_rows = (
        select(LoginAttempt.id)
        .where(LoginAttempt.last_failed_at <= datetime.now(UTC) - get_block_time())
        # Another login may be using a row right now. Skip it instead of waiting.
        .with_for_update(skip_locked=True)
    )
    db.execute(delete(LoginAttempt).where(LoginAttempt.id.in_(old_rows)))
