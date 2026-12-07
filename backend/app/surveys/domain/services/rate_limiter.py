from abc import ABC, abstractmethod


class RateLimiter(ABC):
    """Brute-force protection for the public order lookup."""

    @abstractmethod
    def check(self, client_key: str) -> None:
        """Register an attempt; raise TooManyRequests when over the limits."""

    @abstractmethod
    def record_failure(self, client_key: str, context: str) -> None:
        """Register a failed lookup."""
