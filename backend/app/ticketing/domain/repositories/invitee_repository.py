from abc import ABC, abstractmethod

from app.ticketing.domain.models.invitee import Invitee


class InviteeRepository(ABC):
    @abstractmethod
    async def get_invitees(self, occurrence_id: int) -> list[Invitee]:
        """Invitees of an occurrence, ordered by first name, last name, then email."""

    @abstractmethod
    async def find_invitee(self, invitee_id: int) -> Invitee | None:
        """Return an invitee by id."""

    @abstractmethod
    async def find_by_email(self, occurrence_id: int, email: str) -> Invitee | None:
        """Return the invitee of an occurrence with this (normalized) email."""

    @abstractmethod
    async def find_by_linked_attendee(self, occurrence_id: int, attendee_id: str) -> Invitee | None:
        """Return the invitee an admin linked to this ticket holder."""

    @abstractmethod
    async def save_invitee(self, invitee: Invitee) -> Invitee:
        """Insert or update."""

    @abstractmethod
    async def save_invitees(self, invitees: list[Invitee]) -> None:
        """Update several existing invitees."""

    @abstractmethod
    async def add_invitees(self, invitees: list[Invitee]) -> None:
        """Insert several new invitees."""

    @abstractmethod
    async def delete_invitee(self, invitee_id: int) -> bool:
        """Delete an invitee. False when it did not exist."""

    @abstractmethod
    async def delete_invitees_by_id(self, invitee_ids: list[int]) -> int:
        """Delete several invitees. Returns the number deleted."""

    @abstractmethod
    async def delete_invitees(self, occurrence_id: int) -> int:
        """Delete every invitee of an occurrence. Returns the number deleted."""
