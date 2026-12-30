from abc import ABC, abstractmethod


class SecretUnreadable(Exception):
    """Encrypted with another key: it must be entered again."""


class SecretCipher(ABC):
    """Encrypts what must be stored but never be readable in the database or a backup."""

    @abstractmethod
    def encrypt(self, secret: str) -> str:
        """Raises `BusinessRuleViolation` when the server has no key."""

    @abstractmethod
    def decrypt(self, encrypted: str) -> str:
        """Raises `SecretUnreadable`."""
