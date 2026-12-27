from abc import ABC, abstractmethod


class RateLimiter(ABC):
    """Brute-force protection for public routes reached without an account (survey order lookup,
    unsubscribe links). One instance per process, shared by those routes."""

    @abstractmethod
    def check(self, client_key: str) -> None:
        """Register an attempt; raise TooManyRequests when over the limits."""

    @abstractmethod
    def record_failure(self, client_key: str, context: str) -> None:
        """Register a failed lookup (unknown order, unknown unsubscribe link)."""
