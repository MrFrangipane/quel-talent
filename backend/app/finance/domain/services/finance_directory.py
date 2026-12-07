import uuid
from abc import ABC, abstractmethod

from app.finance.domain.models.expense_report import Member, OccurrenceLabel


class FinanceDirectory(ABC):
    """Anti-corruption port: what finance needs to know about members, events and departments,
    which are owned by other contexts."""

    @abstractmethod
    async def find_member(self, user_id: uuid.UUID) -> Member | None:
        """Return a member by user id."""

    @abstractmethod
    async def find_occurrence_label(self, occurrence_id: int) -> OccurrenceLabel | None:
        """Return the event id and names of an occurrence."""

    @abstractmethod
    async def department_names(self) -> dict[int, str]:
        """Department names by id."""
