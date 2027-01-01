"""Limits how many requests one caller can send. Counts are kept in memory."""

import math
from collections import deque
from threading import Lock
from time import monotonic

from app.core.config import settings
from app.core.errors import TooManyRequestsError

MINUTE = 60
HOUR = 60 * 60


class RateLimiter:
    """Allows a number of requests for each key, such as an IP address, in a time window."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.request_times: dict[str, deque[float]] = {}
        self.next_cleanup = 0.0
        # Requests run in several threads, and they all share these counts.
        self.lock = Lock()

    def check(self, key: str) -> None:
        """Count this request, or raise a 429 error if the key has no requests left."""
        with self.lock:
            now = monotonic()
            self.remove_old_keys(now)
            times = self.request_times.setdefault(key, deque())
            while times and times[0] <= now - self.window_seconds:
                times.popleft()

            if len(times) >= self.max_requests:
                retry_after = math.ceil(times[0] + self.window_seconds - now)
                raise TooManyRequestsError(
                    "TOO_MANY_REQUESTS", "Too many requests. Try again later.", retry_after
                )
            times.append(now)

    def remove_old_keys(self, now: float) -> None:
        """Forget callers who stopped sending requests, so the memory does not keep growing."""
        if now < self.next_cleanup:
            return
        self.next_cleanup = now + self.window_seconds
        for key, times in list(self.request_times.items()):
            if times[-1] <= now - self.window_seconds:
                del self.request_times[key]


login_limiter = RateLimiter(settings.login_limit_per_minute, MINUTE)
signup_limiter = RateLimiter(settings.signup_limit_per_hour, HOUR)
refresh_limiter = RateLimiter(settings.refresh_limit_per_minute, MINUTE)
apply_limiter = RateLimiter(settings.apply_limit_per_hour, HOUR)
public_jobs_limiter = RateLimiter(settings.public_jobs_limit_per_minute, MINUTE)
user_limiter = RateLimiter(settings.user_limit_per_minute, MINUTE)
