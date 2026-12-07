import logging
import time
from collections import defaultdict, deque

from app.shared.domain.errors import TooManyRequests
from app.surveys.domain.services.rate_limiter import RateLimiter

_logger = logging.getLogger(__name__)


class InMemoryRateLimiter(RateLimiter):
    """Per-client sliding windows: at most `max_attempts` lookups per `attempt_window` seconds and
    `max_failures` failed lookups per `failure_window` seconds. Single-process only."""

    def __init__(
        self,
        max_attempts: int = 10,
        attempt_window: int = 60,
        max_failures: int = 8,
        failure_window: int = 15 * 60,
    ):
        self._max_attempts = max_attempts
        self._attempt_window = attempt_window
        self._max_failures = max_failures
        self._failure_window = failure_window
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _prune(entries: deque[float], window: int, now: float) -> None:
        while entries and entries[0] < now - window:
            entries.popleft()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        attempts = self._attempts[client_key]
        failures = self._failures[client_key]
        self._prune(attempts, self._attempt_window, now)
        self._prune(failures, self._failure_window, now)
        if len(attempts) >= self._max_attempts or len(failures) >= self._max_failures:
            _logger.warning("Survey order lookup rate-limited for client %s", client_key)
            raise TooManyRequests("Trop de tentatives, réessayez plus tard")
        attempts.append(now)

    def record_failure(self, client_key: str, context: str) -> None:
        failures = self._failures[client_key]
        failures.append(time.monotonic())
        if len(failures) >= 3:
            _logger.warning(
                "Suspicious repeated survey lookup failures: client=%s %s failure_count=%s",
                client_key,
                context,
                len(failures),
            )
