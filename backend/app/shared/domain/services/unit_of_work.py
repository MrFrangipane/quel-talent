from abc import ABC, abstractmethod


class UnitOfWork(ABC):
    """The request's transaction. It is committed when the request ends: only a use case that must be saved
    before a side effect it cannot take back (e.g. an email) commits by itself."""

    @abstractmethod
    async def commit(self) -> None:
        """Save everything now. The database cannot be used any more during this request."""
