import uuid
from abc import ABC, abstractmethod

from app.finance.domain.models.expense_report import EditionLabel, Member


class FinanceDirectory(ABC):
    """Anti-corruption port: what finance needs to know about members, events and departments,
    which are owned by other contexts."""

    @abstractmethod
    async def find_member(self, user_id: uuid.UUID) -> Member | None:
        """Return a member by user id."""

    @abstractmethod
    async def find_edition_label(self, edition_id: int) -> EditionLabel | None:
        """Return the event id and names of an edition."""

    @abstractmethod
    async def department_names(self) -> dict[int, str]:
        """Department names by id."""
